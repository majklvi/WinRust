"""Token trees and string literals used by the Czech localization tooling."""

from bisect import bisect_left
from dataclasses import dataclass
import re


LEX = re.compile(
    r'(?P<space>[\s\ufeff]+)|(?P<line>//[^\r\n]*)|(?P<block>/\*)|'
    r'(?P<raw>(?P<prefix>br|cr|r)(?P<hashes>\#{0,255})")|'
    r'(?P<string>(?:b|c)?"(?:[^"\\]|\\[\s\S])*")|'
    r"(?P<char>b?'(?:[^'\\\r\n]|\\(?:u\{[0-9a-fA-F_]+\}|x[0-9a-fA-F]{2}|[^\r\n]))')|"
    r'(?P<word>(?:r\#)?\w+)|(?P<symbol>::|=>|.)',
    re.DOTALL,
)
BLOCK_MARKER = re.compile(r'/\*|\*/')
ESCAPE = re.compile(r'\\(?:[nrt0\\\'"]|x[0-9a-fA-F]{2}|u\{[0-9a-fA-F_]+\}|\n[ \t\r\n]*|.)', re.DOTALL)
ESCAPES = {'n': '\n', 'r': '\r', 't': '\t', '0': '\0', '\\': '\\', '"': '"', "'": "'"}
BRACKETS = {'(': ')', '[': ']', '{': '}'}
CLOSING = frozenset(BRACKETS.values())
OPERAND_PREFIXES = frozenset({
    'as', 'break', 'if', 'in', 'let', 'match', 'return', 'while', 'yield',
    '!', '&', '|', '^', '*', '/', '%', '+', '-', '=', '=>', '<', '>', ':',
})


@dataclass(frozen=True, slots=True)
class Token:
    text: str
    start: int
    end: int
    kind: str


def tokenize(source):
    offset = 0
    while offset < len(source):
        match = LEX.match(source, offset)
        kind, end = match.lastgroup, match.end()
        if kind == 'block':
            depth = 1
            for marker in BLOCK_MARKER.finditer(source, end):
                depth += 1 if marker[0] == '/*' else -1
                if depth == 0:
                    end = marker.end()
                    break
            else:
                raise ValueError(f'unclosed block comment at offset {offset}')
        elif kind == 'raw':
            closing = '"' + match['hashes']
            close = source.find(closing, end)
            if close < 0:
                raise ValueError(f'unclosed raw string at offset {offset}')
            end = close + len(closing)
            kind = 'string' if match['prefix'] == 'r' else 'opaque'
        elif kind == 'string' and match[0][0] != '"':
            kind = 'opaque'
        if kind not in ('space', 'line', 'block'):
            yield Token(source[offset:end], offset, end, kind)
        offset = end


def literal(tokens):
    """Return a decoded Rust str literal, or None for a different expression."""
    if len(tokens) != 1 or tokens[0].kind != 'string':
        return None
    text = tokens[0].text.replace('\r\n', '\n')
    if text.startswith('r'):
        start = text.index('"')
        return text[start + 1:-start]

    def unescape(match):
        code = match[0][1:]
        if code in ESCAPES:
            return ESCAPES[code]
        if code.startswith('x') and len(code) == 3:
            return chr(int(code[1:], 16))
        if code.startswith('u{'):
            return chr(int(code[2:-1].replace('_', ''), 16))
        if code.startswith('\n'):
            return ''
        raise ValueError(f'unknown Rust escape {match[0]!r}')

    return ESCAPE.sub(unescape, text[1:-1])


def quote(text):
    r"""Encode a str as a cooked Rust literal (Rust uses \u{...} escapes)."""
    encoded = []
    for ch in text:
        if ch in ('"', '\\'):
            encoded.append('\\' + ch)
        elif ch == '\n':
            encoded.append(r'\n')
        elif ch == '\r':
            encoded.append(r'\r')
        elif ch == '\t':
            encoded.append(r'\t')
        elif ord(ch) < 32 or ord(ch) == 127:
            encoded.append(r'\u{' + f'{ord(ch):x}' + '}')
        else:
            encoded.append(ch)
    return '"' + ''.join(encoded) + '"'


class RustSource:
    def __init__(self, source):
        self.source = source
        self.tokens = list(tokenize(source))
        self.words = [token.text for token in self.tokens]
        self.newlines = [match.start() for match in re.finditer('\n', source)]
        stack = []
        self.ends = {}
        for index, word in enumerate(self.words):
            if word in BRACKETS:
                stack.append(index)
            elif word in CLOSING:
                if not stack or BRACKETS[self.words[stack[-1]]] != word:
                    raise ValueError(f'unmatched {word} on line {self.line(index)}')
                self.ends[stack.pop()] = index
        if stack:
            raise ValueError(f'unclosed {self.words[stack[-1]]} on line {self.line(stack[-1])}')

    def line(self, index):
        return bisect_left(self.newlines, self.tokens[index].start) + 1

    def top_level(self, start, end):
        while start < end:
            yield start
            start = self.ends.get(start, start) + 1

    def _generic_end(self, start, end):
        depth = 1
        for index in self.top_level(start + 1, end):
            word = self.words[index]
            if word == '<':
                depth += 1
            elif word == '>' and self.words[index - 1] != '-':
                # The arrow in a function type is lexed as two tokens.
                depth -= 1
                if depth == 0:
                    return index
        return None

    def split(self, start, end, separator=','):
        """Return half-open token ranges, skipping token trees and generic paths."""
        index = start
        expect_operand = True
        while index < end:
            word = self.words[index]
            if word == separator:
                yield start, index
                start = index + 1
            elif word == '<':
                turbofish = index > start and self.words[index - 1] == '::'
                if turbofish or expect_operand:
                    close = self._generic_end(index, end)
                    if close is not None and (turbofish or self.words[close + 1:close + 2] == ['::']):
                        index = close + 1
                        expect_operand = False
                        continue
                    if turbofish:
                        raise ValueError(f'unclosed Rust generic arguments on line {self.line(index)}')
                next_index = index + 1
                if (next_index < end and self.words[next_index] == '<'
                        and self.tokens[index].end == self.tokens[next_index].start):
                    # The second `<` in a shift does not start a qualified path.
                    index += 1
            expect_operand = word == separator or word in OPERAND_PREFIXES
            index = self.ends.get(index, index) + 1
        if start < end:
            yield start, end

    def value(self, span):
        return literal(self.tokens[slice(*span)])

    def item_end(self, start):
        # A function/module has a body. For a test-only declaration its
        # initializer may have braces, so continue to the semicolon.
        has_body = False
        for index in self.top_level(start, len(self.words)):
            word = self.words[index]
            if word in ('fn', 'mod', 'impl'):
                has_body = True
            if word == ';' or (word == '{' and has_body):
                return self.ends.get(index, index) + 1
        return len(self.words)

    def production(self):
        index = 0
        while index < len(self.words):
            if self.words[index:index + 2] == ['#', '[']:
                end = self.ends[index + 1]
                contents = self.words[index + 2:end]
                if contents in (['cfg', '(', 'test', ')'], ['test'], ['bench']):
                    index = self.item_end(end + 1)
                    continue
            yield index
            index += 1

    def functions(self, indices):
        for index in indices:
            if self.words[index] == 'fn' and self.words[index + 2:index + 3] in (['('], ['<']):
                yield index, self.item_end(index), self.words[index + 1]
