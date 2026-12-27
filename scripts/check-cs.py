"""Audit, export, or import WinRust's Czech localization (Python 3.10+)."""

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from cs_l10n_catalog import collect, emoji_coverage, format_signature, literal_fields
from cs_l10n_rust import RustSource


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 1
TECHNICAL = re.compile(
    r'(?<![\w-])--[a-z][\w-]*|%[A-Za-z][A-Za-z0-9_]*%|'
    r'\b[\w.-]+\.(?:exe|dll|cpl|msc|txt|json)\b|'
    r'\b(?:(?:Win|Ctrl|Alt|Shift)\+)+(?:Space|Enter|Tab|Delete|Del|Esc|PrtSc|F\d+|[A-Z]\b|[0-9]+(?:[/…][0-9]+)*|[.↵])'
)


def revision(root):
    result = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=root, capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def problem(row, cs):
    en = row['en']
    if row['type'] == 'tf' and format_signature(en) != format_signature(cs):
        return 'format fields or specifiers differ'
    if row['type'] != 'tf' and literal_fields(en) != literal_fields(cs):
        return 'literal brace fields differ'
    lost = Counter(TECHNICAL.findall(en)) - Counter(TECHNICAL.findall(cs))
    if row['path'] == 'plugins/rust-explorer/src/actions/mod.rs' and row['context'] == 'new_text_name':
        # The default name of a document the user is about to create is display text.
        if Path(cs).suffix != Path(en).suffix:
            return 'default document extension differs'
        lost.clear()
    if lost:
        return 'missing technical text: ' + ', '.join(sorted(lost))
    if en.split('\t')[1:] != cs.split('\t')[1:]:
        return 'tab-separated shortcut hints differ'
    for control in ('\n', '\r', '\0'):
        if en.count(control) != cs.count(control):
            return f'number of {control!r} control characters differs'
    return None


def marked_exceptions(root, rows):
    path = root / 'scripts/cs-l10n-exceptions.json'
    declared = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    known = {row['id']: row for row in rows}
    for identifier, reason in declared.items():
        if identifier not in known or not isinstance(reason, str) or not reason.strip():
            raise ValueError(f'unknown or unexplained exception: {identifier}')
        if known[identifier]['status'] not in ('missing', 'review'):
            raise ValueError(f'obsolete exception: {identifier}')
    for row in rows:
        reason = declared.get(row['id'])
        if row['status'] == 'missing' and row['en'] == row['ru'] == '':
            reason = 'Both required language arms deliberately render no text.'
        if reason:
            row['status'] = 'exception'
            row['reason'] = reason


def summary(rows, files, commit):
    groups = defaultdict(list)
    for row in rows:
        groups[row['component'], row['type']].append(row)
    metrics = {}
    for (name, kind), group in sorted(groups.items()) + [(('all', 'all'), rows)]:
        metrics.setdefault(name, {})[kind] = {
            'occurrences': dict(Counter(row['status'] for row in group)),
            'unique_en': {state: len({row['en'] for row in group if row['status'] == state and row['en'] is not None})
                          for state in sorted({row['status'] for row in group})},
            'unique_en_total': len({row['en'] for row in group if row['en'] is not None}),
        }
    return {'commit': commit, 'files': files, 'groups': metrics}


def audit(rows, sources, commit, *, details=False, machine=False):
    errors = []
    for row in rows:
        if row['status'] == 'present':
            try:
                reason = problem(row, row['cs'])
            except ValueError as exc:
                reason = str(exc)
            if reason:
                errors.append({'path': row['path'], 'line': row['line'], 'reason': reason, 'en': row['en']})
    report = summary(rows, len(sources), commit)
    report['topbar_palette'] = emoji_coverage(sources)
    report['translation_errors'] = errors
    if machine:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f'HEAD {commit or "(unknown)"} | {len(sources)} Rust sources | working tree')
        print(f'{"Component":18} {"Type":12}  {"Present":>8} {"Missing":>8} {"Excepted":>8} {"Review":>8}  Unique EN (P/M/X/R)')
        states = ('present', 'missing', 'exception', 'review')
        for name, kinds in report['groups'].items():
            for kind, counts in kinds.items():
                occurrence = ' '.join(f'{counts["occurrences"].get(state, 0):8}' for state in states)
                unique = '/'.join(str(counts['unique_en'].get(state, 0)) for state in states)
                print(f'{name:18} {kind:12}  {occurrence}  {unique}')
        for kind, counts in report['topbar_palette'].items():
            print(f'Topbar {kind} palette: {counts["present"]} present, {counts["missing"]} missing')
        if details:
            for row in rows:
                if row['status'] != 'present':
                    print(f'{row["path"]}:{row["line"]} {row["status"]} {row["type"]}: {row["en"]!r}'
                          + (f' ({row["reason"]})' if 'reason' in row else ''))
        for error in errors:
            print(f'{error["path"]}:{error["line"]}: {error["reason"]} ({error["en"]!r})')
        print(f'{len(errors)} translation validation error(s)')
    return bool(errors or any(row['status'] in ('missing', 'review') for row in rows)
                or any(counts['missing'] for counts in report['topbar_palette'].values()))


def planned_edits(sources, entries, incoming):
    if incoming.get('schema') != SCHEMA or not isinstance(incoming.get('entries'), list):
        raise ValueError('unsupported Czech catalog schema')
    existing = {item.row['id']: item for item in entries}
    edits = defaultdict(list)
    seen = set()
    for row in incoming['entries']:
        identifier = row['id']
        if identifier in seen:
            raise ValueError(f'duplicate catalog ID: {identifier}')
        seen.add(identifier)
        desired = row['cs']
        if desired == row['base_cs']:
            continue
        current = existing.get(identifier)
        where = f'{row["path"]}:{row["line"]} ({row["en"]!r})'
        if current is None or any(current.row[key] != row[key] for key in ('path', 'type', 'context', 'en', 'ru', 'source')):
            raise ValueError(f'source changed since export: {where}')
        if not isinstance(desired, str) or not desired.strip() or current.start is None:
            raise ValueError(f'unsupported translation edit: {where}')
        if current.row['cs'] not in (row['base_cs'], desired):
            raise ValueError(f'Czech text changed since export: {where}')
        reason = problem(current.row, desired)
        if reason:
            raise ValueError(f'{where}: {reason}')
        if current.row['cs'] != desired:
            edits[current.row['path']].append(current.edit(desired))

    updated = {}
    for path, changes in edits.items():
        source = sources[path]
        end_of_next = len(source)
        for start, end, replacement in sorted(changes, reverse=True):
            if end > end_of_next:
                raise ValueError(f'overlapping edits in {path}')
            source = source[:start] + replacement + source[end:]
            end_of_next = start
        RustSource(source)
        source.encode('utf-8')  # Validate all target bytes before writing any file.
        updated[path] = source
    return updated, sum(len(changes) for changes in edits.values())


def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(mode='wb', dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(data)
        except BaseException:
            handle.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        shutil.copymode(path, temp)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def apply_edits(root, sources, updated):
    for relative in updated:
        path = root / relative
        if not path.resolve().is_relative_to(root) or path.read_bytes() != sources[relative].encode('utf-8'):
            raise ValueError(f'source changed during import: {relative}')
    for relative, source in updated.items():
        path = root / relative
        if not path.resolve().is_relative_to(root) or path.read_bytes() != sources[relative].encode('utf-8'):
            raise ValueError(f'source changed during import: {relative}')
        atomic_write(path, source.encode('utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command')
    check = commands.add_parser('audit', help='check coverage and formatting')
    check.add_argument('--details', action='store_true')
    check.add_argument('--json', action='store_true')
    export = commands.add_parser('export', help='export a UTF-8 JSON catalog')
    export.add_argument('catalog', type=Path)
    export.add_argument('--component')
    ingest = commands.add_parser('import', help='validate a catalog and preview changes')
    ingest.add_argument('catalog', type=Path)
    ingest.add_argument('--apply', action='store_true', help='write the previewed changes to Rust sources')
    args = parser.parse_args()

    try:
        sources, entries = collect(ROOT)
        rows = [item.row for item in entries]
        marked_exceptions(ROOT, rows)
        if args.command == 'import':
            catalog = json.loads(args.catalog.read_text(encoding='utf-8-sig'))
            updated, count = planned_edits(sources, entries, catalog)
            if args.apply:
                apply_edits(ROOT, sources, updated)
            verb = 'Updated' if args.apply else 'Would update'
            print(f'{verb} {count} Czech translation(s) in {len(updated)} file(s)')
        elif args.command == 'export':
            selected = [row for row in rows if not args.component or row['component'] == args.component]
            catalog = {'schema': SCHEMA, 'commit': revision(ROOT), 'entries': selected}
            with args.catalog.open('x', encoding='utf-8', newline='\n') as handle:
                json.dump(catalog, handle, ensure_ascii=False, indent=2)
                handle.write('\n')
            print(f'Exported {len(selected)} entries to {args.catalog}')
        else:
            return audit(rows, sources, revision(ROOT), details=getattr(args, 'details', False),
                         machine=getattr(args, 'json', False))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'Czech localization: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
