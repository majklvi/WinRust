"""Extract WinRust's text calls, shared tables, and shortcut labels."""

from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re

from cs_l10n_rust import RustSource, quote


TABLE_PATH = 'common/src/tables.rs'
SHORTCUT_PATH = 'common/src/shortcuts/catalog.rs'
SPOTIFY_SOURCE = 'plugins/view-bar-spotify/src/'
LANGUAGES = frozenset('ar cs de es fr ja ko pl pt tr tw uk zh'.split())
STATIC_GROUPS = (
    ('src/main.rs', 'PLUGINS', 'Tr', 1),
    ('plugins/topbar/src/main.rs', 'WINX_TOOLS', None, 1),
    ('plugins/topbar/src/main.rs', 'WINX_POWER', None, 1),
    ('plugins/topbar/src/emoji.rs', 'CATS', None, 1),
    ('common/src/style/glass.rs', 'START_LINKS', None, 2),
    ('plugins/rust-search/src/run.rs', 'KNOWN', None, 2),
    ('plugins/rust-search/src/quick.rs', 'SETTINGS', None, 2),
    ('plugins/oxid-settings/src/accent.rs', 'ACCENTS', None, 1),
    ('plugins/wintools/src/gui/mod.rs', 'TOOLS', None, 2),
    ('src/install/wintools_links.rs', 'WT_LINKS', None, 1),
    ('common/src/assoc.rs', 'WT_TYPES', None, 3),
)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False).encode('utf-8')).hexdigest()


def format_signature(text):
    fields = re.findall(r'\{\{|\}\}|\{[^{}]*\}|[{}]', text)
    if '{' in fields or '}' in fields:
        raise ValueError('unpaired format brace')
    # Named/indexed arguments can move. Implicit arguments consume values
    # in order, as does a precision of ".*" even for an indexed value.
    implicit = [field for field in fields if field in ('{}', '{:}') or
                field.startswith('{:') or '.*' in field]
    return {'implicit': implicit, 'other': sorted((Counter(fields) - Counter(implicit)).elements())}


def literal_fields(text):
    return sorted(re.findall(r'\{[^{}]*\}', text))


def component(path):
    parts = Path(path).parts
    return parts[1] if parts[0] == 'plugins' else 'installer' if parts[0] == 'src' else parts[0]


@dataclass
class Entry:
    row: dict
    start: int | None = None
    end: int | None = None
    prefix: str = ''
    suffix: str = ''
    czech_tokens: range = range(0)

    def edit(self, translation):
        return self.start, self.end, self.prefix + quote(translation) + self.suffix


def entry(path, line, kind, context, en, ru, cs, source):
    return Entry({
        'path': path, 'line': line, 'component': component(path), 'type': kind,
        'context': context, 'en': en, 'ru': ru, 'cs': cs, 'base_cs': cs,
        'format': format_signature(en) if kind == 'tf' else literal_fields(en) if en else None,
        'status': 'present' if cs else 'missing',
        'source': digest(source),
    })


def macro_entries(path, rust):
    words = rust.words
    indices = list(rust.production())
    functions = list(rust.functions(indices))
    calls = []
    czech_tokens = set()
    for index in indices:
        if words[index] not in ('t', 'tf') or words[index + 1:index + 2] != ['!']:
            continue
        closing = rust.ends.get(index + 2)
        if closing is None or words[index + 3:index + 4] in (['@'], ['$']):
            continue
        args = list(rust.split(index + 3, closing))
        if len(args) < 2:
            continue
        arms = {}
        for start, end in args[2:]:
            if words[start] not in LANGUAGES or words[start + 1:start + 2] != [':']:
                break
            arms.setdefault(words[start], []).append((start + 2, end))
        cs_spans = arms.get('cs', [])
        czech_tokens.update(i for start, end in cs_spans for i in range(start - 3, end))
        calls.append((index, closing, args, cs_spans))

    for index, closing, args, cs_spans in calls:
        kind = words[index]
        ru, en = (rust.value(span) for span in args[:2])
        context = '::'.join(name for start, end, name in functions if start <= index < end) or '<module>'
        cs = rust.value(cs_spans[0]) if len(cs_spans) == 1 else None
        mutable = en is not None and (not cs_spans or cs is not None)
        preserved = [words[i] for i in range(index, closing) if i not in czech_tokens]
        # A terminal comma is syntactic trivia for identity and staleness.
        if preserved[-1] == ',':
            preserved.pop()
        item = entry(path, rust.line(index), kind if mutable else 'expression', context, en, ru, cs, preserved)
        if not mutable:
            item.row['status'] = 'review'
        elif cs_spans:
            start, end = cs_spans[0]
            item.start, item.end = rust.tokens[start].start, rust.tokens[end - 1].end
            item.czech_tokens = range(start - 3, end)
        else:
            item.start = item.end = rust.tokens[args[1][1] - 1].end
            item.prefix = ', cs: '
        yield item


def shortcut_entries(rust):
    words = rust.words
    for index in range(len(words) - 2):
        if words[index:index + 3] == ['actions', '!', '{']:
            for start, end in rust.split(index + 3, rust.ends[index + 2], ';'):
                fields = list(rust.split(start, end))
                if len(fields) != 6:
                    raise ValueError(f'unknown actions! row on line {rust.line(start)}')
                key = rust.value(fields[1])
                labels_start, labels_end = fields[5]
                labels = list(rust.split(labels_start + 1, labels_end - 1))
                if len(labels) not in (13, 14) or not key or any(rust.value(span) is None for span in labels):
                    raise ValueError(f'unknown actions! label schema on line {rust.line(start)}')
                ru, en = (rust.value(span) for span in labels[:2])
                cs = rust.value(labels[13]) if len(labels) == 14 else None
                kept = words[start:labels[12][1]] + words[labels_end - 1:end]
                item = entry(SHORTCUT_PATH, rust.line(start), 'shortcut', key, en, ru, cs, kept)
                if len(labels) == 14:
                    a, b = labels[13]
                    item.start, item.end = rust.tokens[a].start, rust.tokens[b - 1].end
                else:
                    item.start = item.end = rust.tokens[labels[12][1] - 1].end
                    item.prefix = ', '
                yield item
            return
    raise ValueError('missing actions! catalog')


def array_rows(rust, name):
    words = rust.words
    declaration = next((i + 1 for i in range(len(words) - 1) if words[i:i + 2] == ['const', name]), None)
    if declaration is None:
        raise ValueError(f'missing array {name}')
    equal = next(i for i in rust.top_level(declaration + 1, len(words)) if words[i] == '=')
    value = equal + 2 if words[equal + 1] == '&' else equal + 1
    if words[value] != '[':
        raise ValueError(f'expected an array for {name}')
    return rust.split(value + 1, rust.ends[value])


def emoji_characters(rust):
    for index in range(len(rust.words) - 5):
        if rust.words[index:index + 4] == ['Entry', '{', 'ch', ':']:
            char = rust.value((index + 4, index + 5))
            if not char:
                raise ValueError(f'invalid character entry on line {rust.line(index)}')
            yield char


def emoji_coverage(sources):
    czech = sources.get('plugins/topbar/src/emoji_cs.rs')
    local = RustSource(czech) if czech else None
    counts = {}
    for kind, path, name in [
        ('emoji', 'plugins/topbar/src/emoji_data.rs', 'EMOJIS_CS'),
        ('symbol', 'plugins/topbar/src/emoji/symbols.rs', 'SYMBOLS_CS'),
    ]:
        if path not in sources:
            continue
        chars = list(emoji_characters(RustSource(sources[path])))
        translated = 0
        if local:
            labels = []
            for start, end in array_rows(local, name):
                fields = list(local.split(start + 1, end - 1))
                if len(fields) != 3:
                    raise ValueError(f'{name}: expected character, label and keywords')
                labels.append((local.value(fields[0]), local.value(fields[1])))
            if [char for char, _ in labels] != chars:
                raise ValueError(f'{name}: generated Czech data is out of sync with {path}')
            translated = sum(bool(label) for _, label in labels)
        counts[kind] = {'present': translated, 'missing': len(chars) - translated}
    return counts


def spotify_entries(path, rust):
    """The widget's original EN/PT selector has a third, Czech column."""
    words = rust.words
    indices = list(rust.production())
    functions = list(rust.functions(indices))

    def label(start, end, context, action_fields=0):
        fields = list(rust.split(start + 1, end))
        if len(fields) < 2:
            return None
        en, pt = (rust.value(span) for span in fields[:2])
        if en is None or pt is None or (not en and not pt):
            return None
        legacy_fields = 2 + action_fields
        if len(fields) not in (legacy_fields, legacy_fields + 1):
            raise ValueError(f'unknown widget label schema on line {rust.line(start)}')
        span = fields[2] if len(fields) == legacy_fields + 1 else None
        cs = rust.value(span) if span else None
        tail = span[1] if cs is not None else fields[1][1]
        kept = words[start:fields[1][1]] + words[tail:end]
        item = entry(path, rust.line(start), 'widget', context, en, None, cs, kept)
        item.row['pt'] = pt
        if span and cs is None:
            item.row['status'] = 'review'
        elif span:
            a, b = span
            item.start, item.end = rust.tokens[a].start, rust.tokens[b - 1].end
            item.czech_tokens = range(a - 1, b)
        else:
            item.start = item.end = rust.tokens[fields[1][1] - 1].end
            item.prefix = ', '
        return item

    for i in indices:
        if words[i:i + 2] == ['t', '(']:
            context = '::'.join(name for start, end, name in functions if start <= i < end) or '<module>'
            if item := label(i + 1, rust.ends[i + 1], context):
                yield item
    if path == SPOTIFY_SOURCE + 'widget.rs':
        for name in ('SCENERIES', 'TITLES'):
            for start, end in array_rows(rust, name):
                if item := label(start, end - 1, name, action_fields=1):
                    yield item


def start_shortcut_references(sources):
    path = 'src/install/tools/apps.rs'
    if path in sources:
        rust = RustSource(sources[path])
        words = rust.words
        functions = {name: (start, end) for start, end, name in rust.functions(rust.production())}
        for name in ('st_install', 'ks_install'):
            links = []
            for i in range(*functions.get(name, (0, 0))):
                if words[i:i + 2] != ['tool_install', '(']:
                    continue
                args = list(rust.split(i + 2, rust.ends[i + 1]))
                if len(args) != 3:
                    continue
                start, end = args[2]
                if words[start:start + 2] == ['Some', '('] and rust.ends[start + 1] == end - 1:
                    if label := rust.value((start + 2, end - 1)):
                        links.append((label, rust.line(start)))
            if len(links) != 1:
                raise ValueError(f'{path}: expected one literal Start shortcut in {name}')
            label, line = links[0]
            yield label, {'path': path, 'line': line, 'context': name, 'ru': None}

    path = 'src/update/mod.rs'
    if path in sources:
        rust = RustSource(sources[path])
        name = 'UPDATER_LNK'
        for i in rust.production():
            if rust.words[i:i + 2] != ['const', name]:
                continue
            end = rust.item_end(i) - 1
            equal = next((j for j in rust.top_level(i + 2, end) if rust.words[j] == '='), end)
            if label := rust.value((equal + 1, end)):
                yield label, {'path': path, 'line': rust.line(i), 'context': name, 'ru': None}
                return
        raise ValueError(f'{path}: expected a literal {name}')


def static_references(sources):
    refs = defaultdict(list)
    for path, name, constructor, en_index in STATIC_GROUPS:
        if path not in sources:
            continue
        rust = RustSource(sources[path])
        words = rust.words
        for a, b in array_rows(rust, name):
            rows = ([i + 1 for i in range(a, b - 1) if words[i:i + 2] == [constructor, '(']]
                    if constructor else [a])
            for start in rows:
                args = list(rust.split(start + 1, rust.ends[start]))
                en = rust.value(args[en_index])
                ru = None if name in ('CATS', 'WT_TYPES') else rust.value(args[en_index - 1])
                if en is None:
                    raise ValueError(f'{path}:{rust.line(start)}: expected an English label for {name}')
                refs[en].append({'path': path, 'line': rust.line(start), 'context': name, 'ru': ru})
    for label, ref in start_shortcut_references(sources):
        refs[label].append(ref)
    return refs


def table_entries(rust, refs):
    words = rust.words
    branches = {}
    for i in range(len(words) - 6):
        if words[i:i + 2] != ['Lang', '::'] or words[i + 3:i + 7] != ['=>', 'match', 'en', '{']:
            continue
        lang = words[i + 2]
        fallback = None
        labels = {}
        for start, end in rust.split(i + 7, rust.ends[i + 6]):
            if words[start] == '_':
                fallback = start
                continue
            key = rust.value((start, start + 1))
            if key is None or words[start + 1] != '=>' or key in labels:
                raise ValueError(f'unknown or duplicate table key on line {rust.line(start)}')
            span = (start + 2, end)
            if rust.value(span) is None:
                raise ValueError(f'expected literal table translation on line {rust.line(start)}')
            labels[key] = span
        branches[lang] = labels, fallback

    czech, fallback = branches['Cs']
    if fallback is None:
        raise ValueError('missing fallback in Czech table')
    fallback_offset = rust.tokens[fallback].start
    line_start = rust.source.rfind('\n', 0, fallback_offset) + 1
    indent = rust.source[line_start:fallback_offset]
    if indent.strip():
        raise ValueError('expected the Czech table fallback on its own line')
    newline = '\r\n' if '\r\n' in rust.source else '\n'
    keys = sorted(set(refs).union(*(labels for labels, _ in branches.values())))
    for en in keys:
        references = refs.get(en, [])
        ru = next((ref['ru'] for ref in references if ref['ru'] is not None), None)
        cs_span = czech.get(en)
        cs = rust.value(cs_span) if cs_span else None
        source = [en, [(ref['path'], ref['context'], ref['ru']) for ref in references]]
        line = rust.line(cs_span[0] if cs_span else fallback)
        item = entry(TABLE_PATH, line, 'table', 'text', en, ru, cs, source)
        item.row['references'] = references
        if cs_span:
            item.start = rust.tokens[cs_span[0]].start
            item.end = rust.tokens[cs_span[1] - 1].end
        else:
            item.start = item.end = line_start
            item.prefix = indent + quote(en) + ' => '
            item.suffix = ',' + newline
        yield item


def read_sources(root):
    sources = {}
    for folder in ('src', 'common', 'plugins', 'ReShell'):
        for directory, subdirs, names in os.walk(root / folder):
            subdirs[:] = sorted(d for d in subdirs if d not in ('target', 'tests', 'fixtures', 'vendor')
                                and not d.startswith('.'))
            for name in sorted(names):
                if not name.endswith('.rs') or name == 'tests.rs' or name.endswith('_tests.rs'):
                    continue
                path = Path(directory) / name
                relative = path.relative_to(root).as_posix()
                if not path.resolve().is_relative_to(root):
                    raise ValueError(f'source points outside the repository: {relative}')
                sources[relative] = path.read_bytes().decode('utf-8')
    return sources


def entry_key(item):
    row = item.row
    return row['path'], row['type'], row['context'], row['en'], row['ru']


def guard_repeated_entries(rust, items):
    keys = [entry_key(item) for item in items]
    counts = Counter(keys)
    repeated = [item for key, item in zip(keys, items) if counts[key] > 1]
    if not repeated:
        return
    # Equal labels can swap positions without changing their individual tokens.
    # Include the surrounding source order, preserving idempotence across Czech edits.
    czech_tokens = {i for item in items for i in item.czech_tokens}
    context = digest([rust.words[i].replace('\r\n', '\n') for i in rust.production() if i not in czech_tokens])
    for item in repeated:
        item.row['source'] = digest([item.row['source'], context])


def identify(items):
    keys = [entry_key(item) for item in items]
    counts = Counter(keys)
    occurrences = Counter()
    for key, item in zip(keys, items):
        occurrences[key] += 1
        item.row['id'] = digest([key, occurrences[key]])
        item.row['source'] = digest([item.row['source'], counts[key]])


def collect(root):
    sources = read_sources(root)
    entries = []
    for path, source in sources.items():
        if not (re.search(r'\b(?:t|tf)\s*!', source) or path in (TABLE_PATH, SHORTCUT_PATH)
                or path.startswith(SPOTIFY_SOURCE)):
            continue
        try:
            rust = RustSource(source)
            file_entries = list(macro_entries(path, rust))
            if path.startswith(SPOTIFY_SOURCE):
                file_entries.extend(spotify_entries(path, rust))
            elif path == SHORTCUT_PATH:
                file_entries.extend(shortcut_entries(rust))
            elif path == TABLE_PATH:
                file_entries.extend(table_entries(rust, static_references(sources)))
            guard_repeated_entries(rust, file_entries)
            entries.extend(file_entries)
        except ValueError as exc:
            raise ValueError(f'{path}: {exc}') from exc
    identify(entries)
    return sources, entries
