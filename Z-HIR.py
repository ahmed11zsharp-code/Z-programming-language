from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Union


# =====================================================================
# 1. Z-HIR Nodes (Desugared & Resolved)
# =====================================================================

class HirExpr:
    ztype: str = "unknown"


@dataclass
class HirLiteral(HirExpr):
    value: Union[int, float, bool, str]
    ztype: str


@dataclass
class HirLocal(HirExpr):
    name: str
    mutable: bool
    ztype: str


@dataclass
class HirFieldRef(HirExpr):
    receiver: HirExpr
    field_name: str
    ztype: str


@dataclass
class HirBorrow(HirExpr):
    mutable: bool
    inner: HirExpr
    ztype: str


@dataclass
class HirUnary(HirExpr):
    op: str
    operand: HirExpr
    ztype: str


@dataclass
class HirBinary(HirExpr):
    op: str
    left: HirExpr
    right: HirExpr
    ztype: str


@dataclass
class HirCall(HirExpr):
    callee: str
    receiver: Optional[HirExpr]
    args: List[HirExpr]
    ztype: str


@dataclass
class HirNew(HirExpr):
    type_name: str
    args: List[HirExpr]
    ztype: str


@dataclass
class HirMatchArm:
    pattern: HirExpr
    body: HirExpr


@dataclass
class HirMatch(HirExpr):
    scrutinee: HirExpr
    arms: List[HirMatchArm]
    ztype: str


class HirStmt:
    pass


@dataclass
class HirLet(HirStmt):
    name: str
    mutable: bool
    ztype: str
    init: Optional[HirExpr]


@dataclass
class HirAssign(HirStmt):
    target: HirExpr
    op: str
    value: HirExpr


@dataclass
class HirIf(HirStmt):
    condition: HirExpr
    then_stmts: List[HirStmt]
    else_stmts: List[HirStmt]


@dataclass
class HirWhile(HirStmt):
    condition: HirExpr
    body_stmts: List[HirStmt]


@dataclass
class HirReturn(HirStmt):
    value: Optional[HirExpr]


@dataclass
class HirUnsafe(HirStmt):
    body_stmts: List[HirStmt]


@dataclass
class HirExprStmt(HirStmt):
    expr: HirExpr


@dataclass
class HirFunction:
    name: str
    params: List[Tuple[str, str, bool]]  # (name, type, mutable)
    return_type: str
    body: List[HirStmt]


@dataclass
class HirClass:
    name: str
    kind: str  # "class" or "struct"
    interfaces: List[str]
    fields: Dict[str, Tuple[str, bool]]  # field_name -> (type, mutable)
    methods: Dict[str, HirFunction]


@dataclass
class HirProgram:
    classes: Dict[str, HirClass]
    interfaces: Dict[str, Dict[str, Tuple[List[str], str]]]  # iface -> {fn -> (param_types, ret)}
    diagnostics: List[str] = field(default_factory=list)


# =====================================================================
# 2. Z-HIR Lowerer & Checker
# =====================================================================

NUMERIC_TYPES = {
    "i8", "i16", "i32", "i64", "isize",
    "u8", "u16", "u32", "u64", "usize",
    "f32", "f64",
}


class ZHirLowerer:
    def __init__(self):
        self.diagnostics: List[str] = []
        self.classes: Dict[str, HirClass] = {}
        self.interfaces: Dict[str, Dict[str, Tuple[List[str], str]]] = {}

    def lower_program(self, prog) -> HirProgram:
        # 1. Register interfaces
        for iface in getattr(prog, "interfaces", []):
            sig_map: Dict[str, Tuple[List[str], str]] = {}
            for m in iface.methods:
                p_types = [p.param_type for p in m.params]
                ret = m.return_type or "void"
                sig_map[m.name] = (p_types, ret)
            self.interfaces[iface.name] = sig_map

        # 2. Register classes & structs
        raw_items = [
            *(("class", c) for c in getattr(prog, "classes", [])),
            *(("struct", s) for s in getattr(prog, "structs", [])),
        ]
        for kind, decl in raw_items:
            fields: Dict[str, Tuple[str, bool]] = {
                f.name: (f.field_type, f.mutable) for f in decl.fields
            }
            self.classes[decl.name] = HirClass(
                name=decl.name,
                kind=kind,
                interfaces=list(getattr(decl, "interfaces", [])),
                fields=fields,
                methods={},
            )

        # 3. Verify entry point: class main { fn init() ... }
        main_cls = self.classes.get("main")
        if not main_cls:
            self.diagnostics.append("Z-HIR Error: Missing required entry point `class main`.")
        elif "init" not in {m.name for m in next(d for _, d in raw_items if d.name == "main").methods}:
            self.diagnostics.append("Z-HIR Error: `class main` must define `fn init()`.")

        # 4. Enforce interface contracts & lower method bodies
        for kind, decl in raw_items:
            hir_cls = self.classes[decl.name]
            self._check_interfaces(hir_cls)

            for m in decl.methods:
                if m.body is None:
                    continue
                env: Dict[str, Tuple[str, bool]] = {}
                hir_params: List[Tuple[str, str, bool]] = []
                for p in m.params:
                    if p.is_self:
                        is_mut = p.param_type == "&mut self"
                        ptype = f"&mut {decl.name}" if is_mut else f"&{decl.name}"
                        env["self"] = (ptype, is_mut)
                        hir_params.append(("self", ptype, is_mut))
                    else:
                        env[p.name] = (p.param_type, False)
                        hir_params.append((p.name, p.param_type, False))

                stmts = self._lower_block(m.body, env, hir_cls)
                hir_cls.methods[m.name] = HirFunction(
                    name=m.name,
                    params=hir_params,
                    return_type=m.return_type or "void",
                    body=stmts,
                )

        return HirProgram(
            classes=self.classes,
            interfaces=self.interfaces,
            diagnostics=self.diagnostics,
        )

    def _check_interfaces(self, hir_cls: HirClass) -> None:
        provided = {m.name: m for c_list in [[]] for m in []}
        # Build lookup from class methods if already parsed
        for iface_name in hir_cls.interfaces:
            iface = self.interfaces.get(iface_name)
            if not iface:
                self.diagnostics.append(
                    f"Z-HIR Error: `{hir_cls.name}` implements unknown interface `{iface_name}`."
                )
                continue
            for req_fn, (req_params, req_ret) in iface.items():
                # Check if method was declared on class
                if req_fn not in hir_cls.methods and req_fn not in provided:
                    self.diagnostics.append(
                        f"Z-HIR Interface Error: `{hir_cls.name}` does not implement `{iface_name}::{req_fn}`."
                    )

    def _lower_block(
        self,
        block,
        env: Dict[str, Tuple[str, bool]],
        hir_cls: HirClass,
    ) -> List[HirStmt]:
        scoped = dict(env)
        out: List[HirStmt] = []
        for stmt in block.stmts:
            out.append(self._lower_stmt(stmt, scoped, hir_cls))
        if getattr(block, "tail_expr", None) is not None:
            out.append(HirReturn(value=self._lower_expr(block.tail_expr, scoped, hir_cls)))
        return out

    def _lower_stmt(
        self,
        stmt,
        env: Dict[str, Tuple[str, bool]],
        hir_cls: HirClass,
    ) -> HirStmt:
        stype = type(stmt).__name__

        if stype == "VarDeclStmt":
            init_hir = self._lower_expr(stmt.init_expr, env, hir_cls) if stmt.init_expr else None
            inferred = init_hir.ztype if init_hir else "unknown"
            ann = stmt.annotated_type
            if ann and init_hir and ann != inferred:
                if not (ann in NUMERIC_TYPES and inferred in NUMERIC_TYPES):
                    self.diagnostics.append(
                        f"Z-HIR Type Mismatch: `{stmt.name}` annotated as `{ann}`, got `{inferred}`."
                    )
            final_type = ann or inferred
            env[stmt.name] = (final_type, stmt.mutable)
            return HirLet(name=stmt.name, mutable=stmt.mutable, ztype=final_type, init=init_hir)

        if stype == "AssignStmt":
            target_hir = self._lower_expr(stmt.target, env, hir_cls)
            val_hir = self._lower_expr(stmt.value, env, hir_cls)
            if isinstance(target_hir, HirLocal) and not target_hir.mutable:
                self.diagnostics.append(
                    f"[ZS005] Cannot mutate immutable binding `{target_hir.name}` (declared with `let`)."
                )
            elif isinstance(target_hir, HirFieldRef):
                f_info = hir_cls.fields.get(target_hir.field_name)
                if f_info and not f_info[1]:
                    self.diagnostics.append(
                        f"[ZS005] Cannot mutate immutable field `{target_hir.field_name}`."
                    )
            return HirAssign(target=target_hir, op=stmt.op, value=val_hir)

        if stype == "IfStmt":
            cond_hir = self._lower_expr(stmt.condition, env, hir_cls)
            if cond_hir.ztype not in {"bool", "unknown"}:
                self.diagnostics.append(
                    f"Z-HIR Error: `if` condition must be `bool`, got `{cond_hir.ztype}`."
                )
            then_stmts = self._lower_block(stmt.then_block, env, hir_cls)
            else_stmts: List[HirStmt] = []
            if stmt.else_branch is not None:
                if type(stmt.else_branch).__name__ == "IfStmt":
                    else_stmts = [self._lower_stmt(stmt.else_branch, env, hir_cls)]
                else:
                    else_stmts = self._lower_block(stmt.else_branch, env, hir_cls)
            return HirIf(condition=cond_hir, then_stmts=then_stmts, else_stmts=else_stmts)

        if stype == "WhileStmt":
            cond_hir = self._lower_expr(stmt.condition, env, hir_cls)
            body_stmts = self._lower_block(stmt.body, env, hir_cls)
            return HirWhile(condition=cond_hir, body_stmts=body_stmts)

        if stype == "ForStmt":
            # Desugar `for i in start..end` into a counter `var` + `while` loop
            iter_expr = stmt.iterable
            if type(iter_expr).__name__ == "RangeExpr":
                start_hir = self._lower_expr(iter_expr.start, env, hir_cls) if iter_expr.start else HirLiteral(0, "i32")
                end_hir = self._lower_expr(iter_expr.end, env, hir_cls) if iter_expr.end else HirLiteral(0, "i32")
                loop_env = dict(env)
                loop_env[stmt.binding] = (start_hir.ztype, True)
                op = "<=" if iter_expr.inclusive else "<"
                cond = HirBinary(op=op, left=HirLocal(stmt.binding, True, start_hir.ztype), right=end_hir, ztype="bool")
                body = self._lower_block(stmt.body, loop_env, hir_cls)
                inc = HirAssign(
                    target=HirLocal(stmt.binding, True, start_hir.ztype),
                    op="+=",
                    value=HirLiteral(1, start_hir.ztype),
                )
                return HirIf(
                    condition=HirLiteral(True, "bool"),
                    then_stmts=[
                        HirLet(name=stmt.binding, mutable=True, ztype=start_hir.ztype, init=start_hir),
                        HirWhile(condition=cond, body_stmts=[*body, inc]),
                    ],
                    else_stmts=[],
                )
            iter_hir = self._lower_expr(iter_expr, env, hir_cls)
            loop_env = dict(env)
            loop_env[stmt.binding] = ("unknown", False)
            return HirWhile(
                condition=HirLiteral(True, "bool"),
                body_stmts=[
                    HirLet(name=stmt.binding, mutable=False, ztype="unknown", init=iter_hir),
                    *self._lower_block(stmt.body, loop_env, hir_cls),
                ],
            )

        if stype == "ReturnStmt":
            val_hir = self._lower_expr(stmt.value, env, hir_cls) if stmt.value else None
            return HirReturn(value=val_hir)

        if stype == "UnsafeStmt":
            return HirUnsafe(body_stmts=self._lower_block(stmt.body, env, hir_cls))

        if stype == "ExprStmt":
            return HirExprStmt(expr=self._lower_expr(stmt.expr, env, hir_cls))

        return HirExprStmt(expr=HirLiteral(0, "i32"))

    def _lower_expr(
        self,
        expr,
        env: Dict[str, Tuple[str, bool]],
        hir_cls: HirClass,
    ) -> HirExpr:
        etype = type(expr).__name__

        if etype == "LiteralExpr":
            return HirLiteral(value=expr.value, ztype=expr.ztype)

        if etype == "InterpolatedStringExpr":
            parts_hir = [
                HirLiteral(p, "String") if isinstance(p, str) else self._lower_expr(p, env, hir_cls)
                for p in expr.parts
            ]
            # Desugar string interpolation into a chain of '+' concatenations
            acc: HirExpr = HirLiteral("", "String")
            for part in parts_hir:
                acc = HirBinary(op="+", left=acc, right=part, ztype="String")
            return acc

        if etype == "SelfExpr":
            stype, smut = env.get("self", (f"&{hir_cls.name}", False))
            return HirLocal(name="self", mutable=smut, ztype=stype)

        if etype == "IdentExpr":
            info = env.get(expr.name)
            if not info:
                self.diagnostics.append(f"Z-HIR Error: Undeclared identifier `{expr.name}`.")
                return HirLocal(name=expr.name, mutable=False, ztype="unknown")
            return HirLocal(name=expr.name, mutable=info[1], ztype=info[0])

        if etype == "PathExpr":
            return HirLocal(name="::".join(expr.segments), mutable=False, ztype="unknown")

        if etype == "BorrowExpr":
            inner = self._lower_expr(expr.inner, env, hir_cls)
            if expr.mutable and isinstance(inner, HirLocal) and not inner.mutable:
                self.diagnostics.append(
                    f"[ZS005] Cannot create `&mut` borrow of immutable variable `{inner.name}`."
                )
            prefix = "&mut " if expr.mutable else "&"
            return HirBorrow(mutable=expr.mutable, inner=inner, ztype=f"{prefix}{inner.ztype}")

        if etype == "UnaryExpr":
            operand = self._lower_expr(expr.operand, env, hir_cls)
            ztype = "bool" if expr.op == "!" else operand.ztype
            return HirUnary(op=expr.op, operand=operand, ztype=ztype)

        if etype == "BinaryExpr":
            left = self._lower_expr(expr.left, env, hir_cls)
            right = self._lower_expr(expr.right, env, hir_cls)
            if expr.op in {"==", "!=", "<", ">", "<=", ">=", "&&", "||"}:
                ztype = "bool"
            elif left.ztype == "String" or right.ztype == "String":
                ztype = "String"
            else:
                ztype = left.ztype if left.ztype != "unknown" else right.ztype
            return HirBinary(op=expr.op, left=left, right=right, ztype=ztype)

        if etype == "FieldAccessExpr":
            recv = self._lower_expr(expr.target, env, hir_cls)
            base_type = recv.ztype.removeprefix("&mut ").removeprefix("&")
            target_cls = self.classes.get(base_type)
            ftype = "unknown"
            if target_cls and expr.field in target_cls.fields:
                ftype = target_cls.fields[expr.field][0]
            return HirFieldRef(receiver=recv, field_name=expr.field, ztype=ftype)

        if etype == "CallExpr":
            args_hir = [self._lower_expr(a, env, hir_cls) for a in expr.args]
            # Desugar `obj.method(args)` into explicit receiver call
            if type(expr.callee).__name__ == "FieldAccessExpr":
                recv = self._lower_expr(expr.callee.target, env, hir_cls)
                method_name = expr.callee.field
                base_type = recv.ztype.removeprefix("&mut ").removeprefix("&")
                target_cls = self.classes.get(base_type)
                ret_type = "unknown"
                if target_cls and method_name in target_cls.methods:
                    ret_type = target_cls.methods[method_name].return_type
                return HirCall(
                    callee=f"{base_type}::{method_name}",
                    receiver=recv,
                    args=args_hir,
                    ztype=ret_type,
                )

            callee_name = expr.callee.name if hasattr(expr.callee, "name") else "call"
            ret_type = "void" if callee_name == "print" else "unknown"
            return HirCall(callee=callee_name, receiver=None, args=args_hir, ztype=ret_type)

        if etype == "NewExpr":
            args_hir = [self._lower_expr(a, env, hir_cls) for a in expr.args]
            full_type = (
                f"{expr.type_name}<{', '.join(expr.type_args)}>"
                if expr.type_args
                else expr.type_name
            )
            return HirNew(type_name=full_type, args=args_hir, ztype=full_type)

        if etype == "MatchExpr":
            scrut = self._lower_expr(expr.scrutinee, env, hir_cls)
            arms = [
                HirMatchArm(
                    pattern=self._lower_expr(arm.pattern, env, hir_cls),
                    body=self._lower_expr(arm.body, env, hir_cls),
                )
                for arm in expr.arms
            ]
            arm_type = arms[0].body.ztype if arms else "unknown"
            return HirMatch(scrutinee=scrut, arms=arms, ztype=arm_type)

        return HirLiteral(0, "i32")