from __future__ import annotations
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Tuple


TOKEN_SPEC = [
    ("COMMENT", r"//.*"),
    ("STRING", r'"(?:\\.|[^"\\])*"'),
    ("BOOL", r"\b(?:true|false)\b"),
    ("NUMBER", r"-?\b\d+(?:\.\d+)?\b"),
    ("IDENT", r"[A-Za-z_][A-Za-z0-9_-]*"),
    ("LBRACE", r"\{"),
    ("RBRACE", r"\}"),
    ("LBRACK", r"\["),
    ("RBRACK", r"\]"),
    ("LANGLE", r"<"),
    ("RANGLE", r">"),
    ("EQ", r"="),
    ("COMMA", r","),
    ("SKIP", r"[ \t\r\n]+"),
]
MASTER_RE = re.compile("|".join(f"(?P<{name}>{pat})" for name, pat in TOKEN_SPEC))


def lex_zml(source: str) -> List[Tuple[str, str]]:
    tokens: List[Tuple[str, str]] = []
    pos = 0
    while pos < len(source):
        m = MASTER_RE.match(source, pos)
        if not m:
            raise SyntaxError(f"ZML Syntax Error at index {pos}: unexpected character {source[pos]!r}")
        kind = m.lastgroup
        if kind is None:
            raise SyntaxError(f"ZML Syntax Error at index {pos}: failed to identify token")
        val = m.group()
        pos = m.end()
        if kind in {"SKIP", "COMMENT"}:
            continue
        tokens.append((kind, val))
    return tokens


class ZmlParser:
    def __init__(self, tokens: List[Tuple[str, str]]):
        self.tokens = tokens
        self.pos = 0

    def peek(self) -> Tuple[str, str]:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else ("EOF", "")

    def advance(self) -> Tuple[str, str]:
        tok = self.peek()
        self.pos += 1
        return tok

    def expect(self, expected_kind: str) -> Tuple[str, str]:
        tok = self.advance()
        if tok[0] != expected_kind:
            raise SyntaxError(f"ZML Syntax Error: expected {expected_kind}, got {tok[0]} ({tok[1]!r})")
        return tok

    def parse(self) -> Dict[str, Any]:
        obj = self._parse_object()
        if self.peek()[0] != "EOF":
            raise SyntaxError(f"ZML Syntax Error: unexpected trailing token {self.peek()[1]!r}")
        return obj

    def _parse_object(self) -> Dict[str, Any]:
        self.expect("LBRACE")
        data: Dict[str, Any] = {}
        while self.peek()[0] not in {"RBRACE", "EOF"}:
            self.expect("LANGLE")
            _, key = self.expect("IDENT")
            self.expect("EQ")
            val = self._parse_value()
            self.expect("RANGLE")
            data[key] = val
            if self.peek()[0] == "COMMA":
                self.advance()
        self.expect("RBRACE")
        return data

    def _parse_value(self) -> Any:
        kind, val = self.peek()
        if kind == "STRING":
            self.advance()
            return bytes(val[1:-1], "utf-8").decode("unicode_escape")
        if kind == "NUMBER":
            self.advance()
            return float(val) if "." in val else int(val)
        if kind == "BOOL":
            self.advance()
            return val == "true"
        if kind == "LBRACE":
            return self._parse_object()
        if kind == "LBRACK":
            return self._parse_array()
        raise SyntaxError(f"ZML Syntax Error: invalid value token {kind} ({val!r})")

    def _parse_array(self) -> List[Any]:
        self.expect("LBRACK")
        items: List[Any] = []
        while self.peek()[0] not in {"RBRACK", "EOF"}:
            items.append(self._parse_value())
            if self.peek()[0] == "COMMA":
                self.advance()
        self.expect("RBRACK")
        return items


def loads(source: str) -> Dict[str, Any]:
    return ZmlParser(lex_zml(source)).parse()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python zml.py <file.zml>")
        sys.exit(1)
    src = Path(sys.argv[1]).read_text(encoding="utf-8")
    parsed = loads(src)
    print(json.dumps(parsed, indent=2))
