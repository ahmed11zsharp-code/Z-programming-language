from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Union



# =====================================================================
# 1. Lexer
# =====================================================================

@dataclass
class Token:
    kind: str   # KEYWORD, IDENT, NUMBER, STRING, CHAR, OP, PUNCT, EOF
    value: str
    line: int
    col: int


KEYWORDS = {
    "class", "struct", "interface", "implements",
    "fn", "let", "var", "mut", "self", "new",
    "if", "else", "for", "in", "while", "match", "return",
    "use", "pub", "public", "private", "unsafe",
    "true", "false",
}

MULTI_CHAR_OPS = {
    "->", "=>", "::", "..", "..=",
    "+=", "-=", "*=", "/=", "%=",
    "==", "!=", "<=", ">=", "&&", "||",
}

SINGLE_CHAR_OPS = set("{}()[]:;,+-*/%<>=!&|^~.")


def lex_zsharp(source: str) -> List[Token]:
    tokens: List[Token] = []
    i = 0
    line = 1
    col = 1
    n = len(source)

    while i < n:
        ch = source[i]

        if ch == "\n":
            line += 1
            col = 1
            i += 1
            continue

        if ch.isspace():
            i += 1
            col += 1
            continue

        # Line comments: //
        if ch == "/" and i + 1 < n and source[i + 1] == "/":
            while i < n and source[i] != "\n":
                i += 1
            continue

        # Block comments: /* ... */
        if ch == "/" and i + 1 < n and source[i + 1] == "*":
            i += 2
            col += 2
            while i + 1 < n and not (source[i] == "*" and source[i + 1] == "/"):
                if source[i] == "\n":
                    line += 1
                    col = 1
                else:
                    col += 1
                i += 1
            if i + 1 < n:
                i += 2
                col += 2
            continue

        # String literals: "..."
        if ch == '"':
            start_line, start_col = line, col
            i += 1
            col += 1
            buf: List[str] = []
            while i < n and source[i] != '"':
                if source[i] == "\\" and i + 1 < n:
                    buf.append(source[i : i + 2])
                    i += 2
                    col += 2
                else:
                    if source[i] == "\n":
                        line += 1
                        col = 1
                    else:
                        col += 1
                    buf.append(source[i])
                    i += 1
            if i >= n or source[i] != '"':
                raise SyntaxError(f"Unterminated string literal at {start_line}:{start_col}")
            i += 1
            col += 1
            tokens.append(Token("STRING", "".join(buf), start_line, start_col))
            continue

        # Char literals: 'a' or '\n'
        if ch == "'":
            start_line, start_col = line, col
            i += 1
            col += 1
            if i < n and source[i] == "\\":
                esc = source[i : i + 2]
                i += 2
                col += 2
            elif i < n:
                esc = source[i]
                i += 1
                col += 1
            else:
                raise SyntaxError(f"Unterminated char literal at {start_line}:{start_col}")
            if i >= n or source[i] != "'":
                raise SyntaxError(f"Expected closing ' at {line}:{col}")
            i += 1
            col += 1
            tokens.append(Token("CHAR", esc, start_line, start_col))
            continue

        # Numbers: integers, floats, hex/bin/octal
        if ch.isdigit():
            start_col = col
            buf = []
            if ch == "0" and i + 1 < n and source[i + 1] in "xXbBoO":
                buf.append(source[i : i + 2])
                i += 2
                col += 2
                while i < n and (source[i].isalnum() or source[i] == "_"):
                    if source[i] != "_":
                        buf.append(source[i])
                    i += 1
                    col += 1
                tokens.append(Token("NUMBER", "".join(buf), line, start_col))
                continue

            while i < n and (source[i].isdigit() or source[i] == "_"):
                if source[i] != "_":
                    buf.append(source[i])
                i += 1
                col += 1

            # Float only if followed by a digit (so ranges like 0..5 aren't eaten)
            if i < n and source[i] == "." and (i + 1 < n and source[i + 1].isdigit()):
                buf.append(".")
                i += 1
                col += 1
                while i < n and (source[i].isdigit() or source[i] == "_"):
                    if source[i] != "_":
                        buf.append(source[i])
                    i += 1
                    col += 1

            tokens.append(Token("NUMBER", "".join(buf), line, start_col))
            continue

        # Identifiers and keywords
        if ch.isalpha() or ch == "_":
            start_col = col
            buf = []
            while i < n and (source[i].isalnum() or source[i] == "_"):
                buf.append(source[i])
                i += 1
                col += 1
            ident = "".join(buf)
            kind = "KEYWORD" if ident in KEYWORDS else "IDENT"
            tokens.append(Token(kind, ident, line, start_col))
            continue

        # Multi-character operators
        if i + 2 < n and source[i : i + 3] in MULTI_CHAR_OPS:
            tokens.append(Token("OP", source[i : i + 3], line, col))
            i += 3
            col += 3
            continue

        if i + 1 < n and source[i : i + 2] in MULTI_CHAR_OPS:
            tokens.append(Token("OP", source[i : i + 2], line, col))
            i += 2
            col += 2
            continue

        # Single-character punctuation / operators
        if ch in SINGLE_CHAR_OPS:
            tokens.append(Token("PUNCT", ch, line, col))
            i += 1
            col += 1
            continue

        raise SyntaxError(f"Unexpected character '{ch}' at {line}:{col}")

    tokens.append(Token("EOF", "", line, col))
    return tokens


# =====================================================================
# 2. AST Nodes
# =====================================================================

class Expr:
    pass


@dataclass
class LiteralExpr(Expr):
    value: Union[int, float, bool, str]
    ztype: str  # "i32", "f64", "bool", "String", "char"


@dataclass
class InterpolatedStringExpr(Expr):
    parts: List[Union[str, Expr]]


@dataclass
class IdentExpr(Expr):
    name: str


@dataclass
class SelfExpr(Expr):
    pass


@dataclass
class PathExpr(Expr):
    segments: List[str]  # e.g. ["File", "read_to_string"] or ["Option", "Some"]


@dataclass
class UnaryExpr(Expr):
    op: str  # "-", "!", "*"
    operand: Expr


@dataclass
class BorrowExpr(Expr):
    mutable: bool
    inner: Expr


@dataclass
class BinaryExpr(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass
class RangeExpr(Expr):
    start: Optional[Expr]
    end: Optional[Expr]
    inclusive: bool = False


@dataclass
class CallExpr(Expr):
    callee: Expr
    args: List[Expr]


@dataclass
class FieldAccessExpr(Expr):
    target: Expr
    field: str


@dataclass
class IndexExpr(Expr):
    target: Expr
    index: Expr


@dataclass
class NewExpr(Expr):
    type_name: str
    type_args: List[str]
    args: List[Expr]


@dataclass
class MatchArm:
    pattern: Expr
    body: Expr


@dataclass
class MatchExpr(Expr):
    scrutinee: Expr
    arms: List[MatchArm]


@dataclass
class BlockExpr(Expr):
    stmts: List[Stmt]
    tail_expr: Optional[Expr] = None


class Stmt:
    pass


@dataclass
class VarDeclStmt(Stmt):
    mutable: bool
    name: str
    annotated_type: Optional[str]
    init_expr: Optional[Expr]


@dataclass
class AssignStmt(Stmt):
    target: Expr
    op: str  # "=", "+=", "-=", "*=", "/=", "%="
    value: Expr


@dataclass
class IfStmt(Stmt):
    condition: Expr
    then_block: BlockExpr
    else_branch: Optional[Union[BlockExpr, IfStmt]]


@dataclass
class WhileStmt(Stmt):
    condition: Expr
    body: BlockExpr


@dataclass
class ForStmt(Stmt):
    binding: str
    iterable: Expr
    body: BlockExpr


@dataclass
class ReturnStmt(Stmt):
    value: Optional[Expr]


@dataclass
class UnsafeStmt(Stmt):
    body: BlockExpr


@dataclass
class ExprStmt(Stmt):
    expr: Expr


@dataclass
class FieldDecl:
    visibility: str
    mutable: bool
    name: str
    field_type: str


@dataclass
class ParamDecl:
    name: str
    param_type: str  # includes "&self", "&mut self", "self", or "name: Type"
    is_self: bool = False


@dataclass
class FnDecl:
    visibility: str
    name: str
    params: List[ParamDecl]
    return_type: Optional[str]
    body: Optional[BlockExpr]  # None for interface method signatures


@dataclass
class ClassDecl:
    visibility: str
    name: str
    interfaces: List[str]
    fields: List[FieldDecl]
    methods: List[FnDecl]


@dataclass
class StructDecl:
    visibility: str
    name: str
    fields: List[FieldDecl]
    methods: List[FnDecl]


@dataclass
class InterfaceDecl:
    visibility: str
    name: str
    methods: List[FnDecl]


@dataclass
class UseDecl:
    path: List[str]


@dataclass
class Program:
    imports: List[UseDecl] = field(default_factory=list)
    classes: List[ClassDecl] = field(default_factory=list)
    structs: List[StructDecl] = field(default_factory=list)
    interfaces: List[InterfaceDecl] = field(default_factory=list)


# =====================================================================
# 3. Full Recursive-Descent Parser
# =====================================================================

class ZsharpFullParser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    def peek(self, offset: int = 0) -> Token:
        idx = min(self.pos + offset, len(self.tokens) - 1)
        return self.tokens[idx]

    def advance(self) -> Token:
        tok = self.peek()
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def at(self, kind: str, value: Optional[str] = None, offset: int = 0) -> bool:
        tok = self.peek(offset)
        return tok.kind == kind and (value is None or tok.value == value)

    def eat(self, kind: str, value: Optional[str] = None) -> bool:
        if self.at(kind, value):
            self.advance()
            return True
        return False

    def expect(self, kind: str, value: Optional[str] = None) -> Token:
        tok = self.peek()
        if not self.at(kind, value):
            exp = f"{kind}('{value}')" if value else kind
            raise SyntaxError(
                f"Parse error at {tok.line}:{tok.col}: expected {exp}, got {tok.kind}('{tok.value}')"
            )
        return self.advance()

    def _consume_semicolon_if_present(self) -> None:
        self.eat("PUNCT", ";")

    # --- Top-Level Items ---

    def parse_program(self) -> Program:
        prog = Program()
        while not self.at("EOF"):
            vis = self._parse_optional_visibility()
            if self.at("KEYWORD", "use"):
                prog.imports.append(self.parse_use())
            elif self.at("KEYWORD", "class"):
                prog.classes.append(self.parse_class(vis))
            elif self.at("KEYWORD", "struct"):
                prog.structs.append(self.parse_struct(vis))
            elif self.at("KEYWORD", "interface"):
                prog.interfaces.append(self.parse_interface(vis))
            else:
                tok = self.peek()
                raise SyntaxError(
                    f"Unexpected top-level token {tok.kind}('{tok.value}') at {tok.line}:{tok.col}"
                )
        return prog

    def _parse_optional_visibility(self) -> str:
        if self.at("KEYWORD", "pub") or self.at("KEYWORD", "public"):
            self.advance()
            return "public"
        if self.at("KEYWORD", "private"):
            self.advance()
            return "private"
        return "private"

    def parse_use(self) -> UseDecl:
        self.expect("KEYWORD", "use")
        segments = [self.expect("IDENT").value]
        while self.eat("PUNCT", ".") or self.eat("OP", "::"):
            segments.append(self.expect("IDENT").value)
        self._consume_semicolon_if_present()
        return UseDecl(path=segments)

    def parse_class(self, visibility: str) -> ClassDecl:
        self.expect("KEYWORD", "class")
        name = self.expect("IDENT").value
        interfaces: List[str] = []
        if self.eat("KEYWORD", "implements"):
            interfaces.append(self._parse_type_name())
            while self.eat("PUNCT", ","):
                interfaces.append(self._parse_type_name())

        self.expect("PUNCT", "{")
        fields: List[FieldDecl] = []
        methods: List[FnDecl] = []

        while not self.at("PUNCT", "}") and not self.at("EOF"):
            member_vis = self._parse_optional_visibility()
            if self.at("KEYWORD", "fn"):
                methods.append(self.parse_fn(member_vis, allow_signature_only=False))
            elif self.at("KEYWORD", "let") or self.at("KEYWORD", "var"):
                fields.append(self._parse_field(member_vis))
            else:
                tok = self.peek()
                raise SyntaxError(
                    f"Unexpected class member {tok.kind}('{tok.value}') at {tok.line}:{tok.col}"
                )

        self.expect("PUNCT", "}")
        return ClassDecl(
            visibility=visibility,
            name=name,
            interfaces=interfaces,
            fields=fields,
            methods=methods,
        )

    def parse_struct(self, visibility: str) -> StructDecl:
        self.expect("KEYWORD", "struct")
        name = self.expect("IDENT").value
        self.expect("PUNCT", "{")
        fields: List[FieldDecl] = []
        methods: List[FnDecl] = []

        while not self.at("PUNCT", "}") and not self.at("EOF"):
            member_vis = self._parse_optional_visibility()
            if self.at("KEYWORD", "fn"):
                methods.append(self.parse_fn(member_vis, allow_signature_only=False))
            elif self.at("KEYWORD", "let") or self.at("KEYWORD", "var"):
                fields.append(self._parse_field(member_vis))
            else:
                tok = self.peek()
                raise SyntaxError(
                    f"Unexpected struct member {tok.kind}('{tok.value}') at {tok.line}:{tok.col}"
                )

        self.expect("PUNCT", "}")
        return StructDecl(visibility=visibility, name=name, fields=fields, methods=methods)

    def parse_interface(self, visibility: str) -> InterfaceDecl:
        self.expect("KEYWORD", "interface")
        name = self.expect("IDENT").value
        self.expect("PUNCT", "{")
        methods: List[FnDecl] = []
        while not self.at("PUNCT", "}") and not self.at("EOF"):
            m_vis = self._parse_optional_visibility()
            self.expect("KEYWORD", "fn")
            methods.append(self._parse_fn_after_fn_keyword(m_vis, allow_signature_only=True))
        self.expect("PUNCT", "}")
        return InterfaceDecl(visibility=visibility, name=name, methods=methods)

    def _parse_field(self, visibility: str) -> FieldDecl:
        mutable = self.advance().value == "var"  # 'let' or 'var'
        name = self.expect("IDENT").value
        self.expect("PUNCT", ":")
        ftype = self.parse_type_expr()
        self._consume_semicolon_if_present()
        return FieldDecl(visibility=visibility, mutable=mutable, name=name, field_type=ftype)

    def parse_fn(self, visibility: str, allow_signature_only: bool) -> FnDecl:
        self.expect("KEYWORD", "fn")
        return self._parse_fn_after_fn_keyword(visibility, allow_signature_only)

    def _parse_fn_after_fn_keyword(self, visibility: str, allow_signature_only: bool) -> FnDecl:
        name = self.expect("IDENT").value
        self.expect("PUNCT", "(")
        params: List[ParamDecl] = []

        while not self.at("PUNCT", ")"):
            # Receiver forms: &self, &mut self, self
            if self.at("PUNCT", "&"):
                self.advance()
                if self.eat("KEYWORD", "mut"):
                    self.expect("KEYWORD", "self")
                    params.append(ParamDecl(name="self", param_type="&mut self", is_self=True))
                else:
                    self.expect("KEYWORD", "self")
                    params.append(ParamDecl(name="self", param_type="&self", is_self=True))
            elif self.at("KEYWORD", "self"):
                self.advance()
                params.append(ParamDecl(name="self", param_type="self", is_self=True))
            else:
                p_name = self.expect("IDENT").value
                self.expect("PUNCT", ":")
                p_type = self.parse_type_expr()
                params.append(ParamDecl(name=p_name, param_type=p_type, is_self=False))

            if not self.eat("PUNCT", ","):
                break

        self.expect("PUNCT", ")")

        ret_type: Optional[str] = None
        if self.eat("OP", "->"):
            ret_type = self.parse_type_expr()

        body: Optional[BlockExpr] = None
        if allow_signature_only and self.eat("PUNCT", ";"):
            body = None
        else:
            body = self.parse_block()

        return FnDecl(
            visibility=visibility,
            name=name,
            params=params,
            return_type=ret_type,
            body=body,
        )

    # --- Type Expressions ---

    def _parse_type_name(self) -> str:
        name = self.expect("IDENT").value
        while self.eat("OP", "::") or self.eat("PUNCT", "."):
            name += f".{self.expect('IDENT').value}"
        if self.at("PUNCT", "<"):
            name += self._parse_generic_args_str()
        return name

    def _parse_generic_args_str(self) -> str:
        self.expect("PUNCT", "<")
        parts: List[str] = []
        while not self.at("PUNCT", ">") and not self.at("EOF"):
            parts.append(self.parse_type_expr())
            if not self.eat("PUNCT", ","):
                break
        self.expect("PUNCT", ">")
        return f"<{', '.join(parts)}>"

    def parse_type_expr(self) -> str:
        if self.eat("PUNCT", "&"):
            if self.eat("KEYWORD", "mut"):
                return f"&mut {self.parse_type_expr()}"
            if self.at("PUNCT", "["):
                self.advance()
                inner = self.parse_type_expr()
                self.expect("PUNCT", "]")
                return f"&[{inner}]"
            return f"&{self.parse_type_expr()}"

        if self.eat("PUNCT", "["):
            inner = self.parse_type_expr()
            if self.eat("PUNCT", ";"):
                size_tok = self.expect("NUMBER")
                self.expect("PUNCT", "]")
                return f"[{inner}; {size_tok.value}]"
            self.expect("PUNCT", "]")
            return f"[{inner}]"

        return self._parse_type_name()

    # --- Blocks & Statements ---

    def parse_block(self) -> BlockExpr:
        self.expect("PUNCT", "{")
        stmts: List[Stmt] = []
        tail_expr: Optional[Expr] = None

        while not self.at("PUNCT", "}") and not self.at("EOF"):
            # Handle trailing expression without semicolon before '}'
            if self._starts_expression_only():
                expr = self.parse_expr()
                if self.eat("PUNCT", ";"):
                    stmts.append(ExprStmt(expr=expr))
                elif self.at("PUNCT", "}"):
                    tail_expr = expr
                    break
                elif self._is_assign_op():
                    op = self.advance().value
                    val = self.parse_expr()
                    self._consume_semicolon_if_present()
                    stmts.append(AssignStmt(target=expr, op=op, value=val))
                else:
                    stmts.append(ExprStmt(expr=expr))
            else:
                stmts.append(self.parse_stmt())

        self.expect("PUNCT", "}")
        return BlockExpr(stmts=stmts, tail_expr=tail_expr)

    def _starts_expression_only(self) -> bool:
        return not (
            self.at("KEYWORD", "let")
            or self.at("KEYWORD", "var")
            or self.at("KEYWORD", "if")
            or self.at("KEYWORD", "while")
            or self.at("KEYWORD", "for")
            or self.at("KEYWORD", "return")
            or self.at("KEYWORD", "unsafe")
        )

    def _is_assign_op(self) -> bool:
        tok = self.peek()
        return (tok.kind == "PUNCT" and tok.value == "=") or (
            tok.kind == "OP" and tok.value in {"+=", "-=", "*=", "/=", "%="}
        )

    def parse_stmt(self) -> Stmt:
        if self.at("KEYWORD", "let") or self.at("KEYWORD", "var"):
            mutable = self.advance().value == "var"
            name = self.expect("IDENT").value
            ann_type: Optional[str] = None
            if self.eat("PUNCT", ":"):
                ann_type = self.parse_type_expr()
            init_expr: Optional[Expr] = None
            if self.eat("PUNCT", "="):
                init_expr = self.parse_expr()
            self._consume_semicolon_if_present()
            return VarDeclStmt(
                mutable=mutable,
                name=name,
                annotated_type=ann_type,
                init_expr=init_expr,
            )

        if self.eat("KEYWORD", "if"):
            cond = self.parse_expr()
            then_block = self.parse_block()
            else_branch: Optional[Union[BlockExpr, IfStmt]] = None
            if self.eat("KEYWORD", "else"):
                if self.at("KEYWORD", "if"):
                    self.advance()
                    else_branch = self._parse_if_stmt_after_keyword()
                else:
                    else_branch = self.parse_block()
            return IfStmt(condition=cond, then_block=then_block, else_branch=else_branch)

        if self.eat("KEYWORD", "while"):
            cond = self.parse_expr()
            body = self.parse_block()
            return WhileStmt(condition=cond, body=body)

        if self.eat("KEYWORD", "for"):
            binding = self.expect("IDENT").value
            self.expect("KEYWORD", "in")
            iterable = self.parse_expr()
            body = self.parse_block()
            return ForStmt(binding=binding, iterable=iterable, body=body)

        if self.eat("KEYWORD", "return"):
            val: Optional[Expr] = None
            if not self.at("PUNCT", ";") and not self.at("PUNCT", "}"):
                val = self.parse_expr()
            self._consume_semicolon_if_present()
            return ReturnStmt(value=val)

        if self.eat("KEYWORD", "unsafe"):
            body = self.parse_block()
            return UnsafeStmt(body=body)

        expr = self.parse_expr()
        if self._is_assign_op():
            op = self.advance().value
            rhs = self.parse_expr()
            self._consume_semicolon_if_present()
            return AssignStmt(target=expr, op=op, value=rhs)

        self._consume_semicolon_if_present()
        return ExprStmt(expr=expr)

    def _parse_if_stmt_after_keyword(self) -> IfStmt:
        cond = self.parse_expr()
        then_block = self.parse_block()
        else_branch: Optional[Union[BlockExpr, IfStmt]] = None
        if self.eat("KEYWORD", "else"):
            if self.eat("KEYWORD", "if"):
                else_branch = self._parse_if_stmt_after_keyword()
            else:
                else_branch = self.parse_block()
        return IfStmt(condition=cond, then_block=then_block, else_branch=else_branch)

    # --- Expressions (Precedence Climbing) ---

    def parse_expr(self) -> Expr:
        if self.eat("KEYWORD", "match"):
            return self._parse_match_expr()
        return self._parse_or()

    def _parse_match_expr(self) -> MatchExpr:
        scrutinee = self._parse_or()
        self.expect("PUNCT", "{")
        arms: List[MatchArm] = []
        while not self.at("PUNCT", "}") and not self.at("EOF"):
            pattern = self.parse_expr()
            self.expect("OP", "=>")
            body = self.parse_block() if self.at("PUNCT", "{") else self.parse_expr()
            self.eat("PUNCT", ",")
            arms.append(MatchArm(pattern=pattern, body=body))
        self.expect("PUNCT", "}")
        return MatchExpr(scrutinee=scrutinee, arms=arms)

    def _parse_or(self) -> Expr:
        expr = self._parse_and()
        while self.at("OP", "||"):
            op = self.advance().value
            right = self._parse_and()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def _parse_and(self) -> Expr:
        expr = self._parse_equality()
        while self.at("OP", "&&"):
            op = self.advance().value
            right = self._parse_equality()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def _parse_equality(self) -> Expr:
        expr = self._parse_comparison()
        while self.at("OP") and self.peek().value in {"==", "!="}:
            op = self.advance().value
            right = self._parse_comparison()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def _parse_comparison(self) -> Expr:
        expr = self._parse_range()
        while self.at("OP") and self.peek().value in {"<=", ">="} or (
            self.at("PUNCT") and self.peek().value in {"<", ">"}
        ):
            op = self.advance().value
            right = self._parse_range()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def _parse_range(self) -> Expr:
        expr = self._parse_additive()
        if self.at("OP", "..") or self.at("OP", "..="):
            inclusive = self.advance().value == "..="
            end: Optional[Expr] = None
            if not self.at("PUNCT", "{") and not self.at("PUNCT", ";") and not self.at("PUNCT", ")"):
                end = self._parse_additive()
            return RangeExpr(start=expr, end=end, inclusive=inclusive)
        return expr

    def _parse_additive(self) -> Expr:
        expr = self._parse_multiplicative()
        while self.at("PUNCT") and self.peek().value in {"+", "-"}:
            op = self.advance().value
            right = self._parse_multiplicative()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def _parse_multiplicative(self) -> Expr:
        expr = self._parse_unary()
        while self.at("PUNCT") and self.peek().value in {"*", "/", "%"}:
            op = self.advance().value
            right = self._parse_unary()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def _parse_unary(self) -> Expr:
        if self.eat("PUNCT", "&"):
            mutable = self.eat("KEYWORD", "mut")
            return BorrowExpr(mutable=mutable, inner=self._parse_unary())

        if self.at("PUNCT") and self.peek().value in {"-", "*", "!"}:
            op = self.advance().value
            return UnaryExpr(op=op, operand=self._parse_unary())

        return self._parse_postfix()

    def _parse_postfix(self) -> Expr:
        expr = self._parse_primary()
        while True:
            if self.eat("PUNCT", "("):
                args: List[Expr] = []
                while not self.at("PUNCT", ")"):
                    args.append(self.parse_expr())
                    if not self.eat("PUNCT", ","):
                        break
                self.expect("PUNCT", ")")
                expr = CallExpr(callee=expr, args=args)
            elif self.eat("PUNCT", "."):
                member = self.expect("IDENT").value
                expr = FieldAccessExpr(target=expr, field=member)
            elif self.eat("PUNCT", "["):
                idx = self.parse_expr()
                self.expect("PUNCT", "]")
                expr = IndexExpr(target=expr, index=idx)
            elif self.eat("OP", "::"):
                seg = self.expect("IDENT").value
                if isinstance(expr, PathExpr):
                    expr = PathExpr(segments=[*expr.segments, seg])
                elif isinstance(expr, IdentExpr):
                    expr = PathExpr(segments=[expr.name, seg])
                else:
                    expr = FieldAccessExpr(target=expr, field=seg)
            else:
                break
        return expr

    def _parse_primary(self) -> Expr:
        tok = self.peek()

        if tok.kind == "NUMBER":
            self.advance()
            if "." in tok.value:
                return LiteralExpr(float(tok.value), "f64")
            return LiteralExpr(int(tok.value, 0), "i32")

        if tok.kind == "STRING":
            self.advance()
            return self._parse_string_with_interpolation(tok.value, tok.line, tok.col)

        if tok.kind == "CHAR":
            self.advance()
            return LiteralExpr(tok.value, "char")

        if tok.kind == "KEYWORD" and tok.value in {"true", "false"}:
            self.advance()
            return LiteralExpr(tok.value == "true", "bool")

        if tok.kind == "KEYWORD" and tok.value == "self":
            self.advance()
            return SelfExpr()

        if tok.kind == "KEYWORD" and tok.value == "new":
            self.advance()
            type_name = self.expect("IDENT").value
            type_args: List[str] = []
            if self.at("PUNCT", "<"):
                self.expect("PUNCT", "<")
                while not self.at("PUNCT", ">"):
                    type_args.append(self.parse_type_expr())
                    if not self.eat("PUNCT", ","):
                        break
                self.expect("PUNCT", ">")
            self.expect("PUNCT", "(")
            args: List[Expr] = []
            while not self.at("PUNCT", ")"):
                args.append(self.parse_expr())
                if not self.eat("PUNCT", ","):
                    break
            self.expect("PUNCT", ")")
            return NewExpr(type_name=type_name, type_args=type_args, args=args)

        if tok.kind == "IDENT":
            self.advance()
            return IdentExpr(name=tok.value)

        if self.eat("PUNCT", "("):
            inner = self.parse_expr()
            self.expect("PUNCT", ")")
            return inner

        raise SyntaxError(f"Unexpected token {tok.kind}('{tok.value}') at {tok.line}:{tok.col}")

    def _parse_string_with_interpolation(self, raw: str, line: int, col: int) -> Expr:
        if "{" not in raw:
            return LiteralExpr(raw, "String")

        parts: List[Union[str, Expr]] = []
        idx = 0
        length = len(raw)
        buf: List[str] = []

        while idx < length:
            if raw[idx] == "{":
                if buf:
                    parts.append("".join(buf))
                    buf.clear()
                idx += 1
                brace_depth = 1
                expr_chars: List[str] = []
                while idx < length and brace_depth > 0:
                    if raw[idx] == "{":
                        brace_depth += 1
                    elif raw[idx] == "}":
                        brace_depth -= 1
                        if brace_depth == 0:
                            idx += 1
                            break
                    expr_chars.append(raw[idx])
                    idx += 1
                if brace_depth != 0:
                    raise SyntaxError(f"Unclosed '{{' in interpolated string at {line}:{col}")
                sub_tokens = lex_zsharp("".join(expr_chars))
                sub_expr = ZsharpFullParser(sub_tokens).parse_expr()
                parts.append(sub_expr)
            else:
                buf.append(raw[idx])
                idx += 1

        if buf:
            parts.append("".join(buf))

        return InterpolatedStringExpr(parts=parts)


if __name__ == "__main__":
    sample = """
    use std.fs.File;

    public interface Serializable {
        fn to_json(&self) -> String;
    }

    public class Server implements Serializable {
        private let host: String;
        private var port: u16;

        public fn init(host: String, port: u16) {
            self.host = host;
            self.port = port;
        }

        public fn to_json(&self) -> String {
            return "host={self.host}, port={self.port}";
        }
    }

    class main {
        fn init() {
            var srv = new Server("127.0.0.1", 8080);
            for i in 0..3 {
                print("Tick {i}: {srv.to_json()}");
            }
        }
    }
    """
    if __name__ == "__main__":
        import sys

    if len(sys.argv) < 2:
        print("Usage: python zsharp.py <file.zs>")
        sys.exit(1)

    with open(sys.argv[1], "r", encoding="utf-8") as f:
        source = f.read()

    program = ZsharpFullParser(lex_zsharp(source)).parse_program()
    print(
        f"Parsed {sys.argv[1]}:",
        len(program.imports),
        "imports,",
        len(program.interfaces),
        "interfaces,",
        len(program.classes),
        "classes",
    )
