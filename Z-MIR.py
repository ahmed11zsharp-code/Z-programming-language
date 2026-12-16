from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple
import json


# =====================================================================
# 1. Plain-English Diagnostic Structure (ZS001 - ZS006)
# =====================================================================

@dataclass
class BorrowDiagnostic:
    code: str
    title: str
    what: str
    why: str
    fix: str
    function_name: str
    block_id: str

    def format_cli(self, verbosity: str = "detailed") -> str:
        if verbosity == "concise":
            return f"Error [{self.code}] ({self.title}): {self.what}"
        if verbosity == "standard":
            return (
                f"Error [{self.code}] ({self.title}) in `{self.function_name}`:\n"
                f"  What: {self.what}\n"
                f"  Why:  {self.why}"
            )
        return (
            f"Error [{self.code}] ({self.title}) in `{self.function_name}`:\n"
            f"  What: {self.what}\n"
            f"  Why:  {self.why}\n"
            f"  Fix:  {self.fix}"
        )

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "title": self.title,
            "what": self.what,
            "why": self.why,
            "fix": self.fix,
            "function": self.function_name,
            "block": self.block_id,
        }


# =====================================================================
# 2. Z-MIR Control-Flow Graph (Basic Blocks & Edges)
# =====================================================================

@dataclass
class MirInstruction:
    kind: str  # "BIND", "MOVE", "FIELD_MOVE", "BORROW_SHARED", "BORROW_MUT",
               # "READ", "MUTATE", "RELEASE_BORROW", "DROP", "SCOPE_ENTER", "SCOPE_EXIT"
    target: str
    detail: str = ""
    is_copy: bool = False


@dataclass
class MirBasicBlock:
    block_id: str
    instructions: List[MirInstruction] = field(default_factory=list)
    drops_on_exit: List[str] = field(default_factory=list)
    successors: List[str] = field(default_factory=list)
    conditional_next: Optional[Tuple[str, str]] = None  # (then_block, else_block)


@dataclass
class MirFunctionCfg:
    name: str
    entry_block: str
    blocks: Dict[str, MirBasicBlock] = field(default_factory=dict)


COPY_TYPES = {
    "i8", "i16", "i32", "i64", "isize",
    "u8", "u16", "u32", "u64", "usize",
    "f32", "f64", "bool", "char", "void",
}


def _is_copy_type(ztype: str) -> bool:
    base = ztype.strip()
    if base.startswith("&"):
        return not base.startswith("&mut ")
    return base in COPY_TYPES


class ZMirBuilder:
    def __init__(self):
        self._counter = 0

    def _new_block(self, cfg: MirFunctionCfg, prefix: str = "bb") -> MirBasicBlock:
        bid = f"{prefix}_{self._counter}"
        self._counter += 1
        blk = MirBasicBlock(block_id=bid)
        cfg.blocks[bid] = blk
        return blk

    def build_function(self, hir_fn) -> MirFunctionCfg:
        self._counter = 0
        cfg = MirFunctionCfg(name=hir_fn.name, entry_block="")
        entry = self._new_block(cfg, "entry")
        cfg.entry_block = entry.block_id

        scope_stack: List[List[Tuple[str, str]]] = [[]]
        for p_name, p_type, _ in hir_fn.params:
            entry.instructions.append(
                MirInstruction(kind="BIND", target=p_name, detail=p_type, is_copy=_is_copy_type(p_type))
            )
            scope_stack[-1].append((p_name, p_type))

        exit_block = self._lower_stmts(hir_fn.body, entry, cfg, scope_stack)
        self._emit_scope_exit(exit_block, scope_stack.pop())
        return cfg

    def _emit_scope_exit(self, block: MirBasicBlock, bindings: List[Tuple[str, str]]) -> None:
        for var_name, ztype in reversed(bindings):
            block.instructions.append(MirInstruction(kind="SCOPE_EXIT", target=var_name, detail=ztype))
            if not _is_copy_type(ztype) and not ztype.startswith("&"):
                block.drops_on_exit.append(var_name)
                block.instructions.append(MirInstruction(kind="DROP", target=var_name, detail=ztype))

    def _lower_stmts(
        self,
        stmts: list,
        curr: MirBasicBlock,
        cfg: MirFunctionCfg,
        scope_stack: List[List[Tuple[str, str]]],
    ) -> MirBasicBlock:
        scope_stack.append([])
        for stmt in stmts:
            curr = self._lower_stmt(stmt, curr, cfg, scope_stack)
        self._emit_scope_exit(curr, scope_stack.pop())
        return curr

    def _lower_stmt(
        self,
        stmt,
        curr: MirBasicBlock,
        cfg: MirFunctionCfg,
        scope_stack: List[List[Tuple[str, str]]],
    ) -> MirBasicBlock:
        stype = type(stmt).__name__

        if stype == "HirLet":
            if stmt.init is not None:
                curr = self._lower_expr(stmt.init, curr, cfg, consume_owned=True)
            is_cp = _is_copy_type(stmt.ztype)
            curr.instructions.append(
                MirInstruction(kind="BIND", target=stmt.name, detail=stmt.ztype, is_copy=is_cp)
            )
            scope_stack[-1].append((stmt.name, stmt.ztype))
            return curr

        if stype == "HirAssign":
            curr = self._lower_expr(stmt.value, curr, cfg, consume_owned=True)
            t = stmt.target
            if type(t).__name__ == "HirLocal":
                curr.instructions.append(MirInstruction(kind="MUTATE", target=t.name, detail=stmt.op))
            elif type(t).__name__ == "HirFieldRef":
                root_name = self._root_owner_name(t.receiver)
                if root_name:
                    curr.instructions.append(
                        MirInstruction(kind="MUTATE", target=root_name, detail=f"field.{t.field_name}")
                    )
            return curr

        if stype == "HirIf":
            curr = self._lower_expr(stmt.condition, curr, cfg, consume_owned=False)
            then_entry = self._new_block(cfg, "if_then")
            else_entry = self._new_block(cfg, "if_else")
            join_block = self._new_block(cfg, "if_join")

            curr.conditional_next = (then_entry.block_id, else_entry.block_id)
            curr.successors = [then_entry.block_id, else_entry.block_id]

            then_exit = self._lower_stmts(stmt.then_block, then_entry, cfg, scope_stack)
            then_exit.successors.append(join_block.block_id)

            else_exit = self._lower_stmts(stmt.else_stmts, else_entry, cfg, scope_stack)
            else_exit.successors.append(join_block.block_id)

            return join_block

        if stype == "HirWhile":
            cond_block = self._new_block(cfg, "loop_cond")
            body_entry = self._new_block(cfg, "loop_body")
            after_block = self._new_block(cfg, "loop_exit")

            curr.successors.append(cond_block.block_id)
            cond_block = self._lower_expr(stmt.condition, cond_block, cfg, consume_owned=False)
            cond_block.conditional_next = (body_entry.block_id, after_block.block_id)
            cond_block.successors = [body_entry.block_id, after_block.block_id]

            body_exit = self._lower_stmts(stmt.body_stmts, body_entry, cfg, scope_stack)
            body_exit.successors.append(cond_block.block_id)

            return after_block

        if stype == "HirReturn":
            if stmt.value is not None:
                curr = self._lower_expr(stmt.value, curr, cfg, consume_owned=True)
            for frame in reversed(scope_stack):
                for var_name, ztype in reversed(frame):
                    if not _is_copy_type(ztype) and not ztype.startswith("&"):
                        curr.instructions.append(MirInstruction(kind="DROP", target=var_name, detail=ztype))
            return curr

        if stype == "HirUnsafe":
            return self._lower_stmts(stmt.body_stmts, curr, cfg, scope_stack)

        if stype == "HirExprStmt":
            return self._lower_expr(stmt.expr, curr, cfg, consume_owned=False)

        return curr

    def _root_owner_name(self, expr) -> Optional[str]:
        etype = type(expr).__name__
        if etype == "HirLocal":
            return expr.name
        if etype == "HirFieldRef":
            return self._root_owner_name(expr.receiver)
        if etype == "HirBorrow":
            return self._root_owner_name(expr.inner)
        return None

    def _lower_expr(
        self,
        expr,
        curr: MirBasicBlock,
        cfg: MirFunctionCfg,
        consume_owned: bool,
    ) -> MirBasicBlock:
        etype = type(expr).__name__

        if etype == "HirLocal":
            if not _is_copy_type(expr.ztype) and consume_owned:
                curr.instructions.append(
                    MirInstruction(kind="MOVE", target=expr.name, detail=expr.ztype, is_copy=False)
                )
            else:
                curr.instructions.append(
                    MirInstruction(kind="READ", target=expr.name, detail=expr.ztype, is_copy=_is_copy_type(expr.ztype))
                )
            return curr

        if etype == "HirFieldRef":
            root = self._root_owner_name(expr.receiver)
            if root:
                if not _is_copy_type(expr.ztype) and consume_owned:
                    curr.instructions.append(
                        MirInstruction(
                            kind="FIELD_MOVE",
                            target=root,
                            detail=f"{expr.field_name}:{expr.ztype}",
                        )
                    )
                else:
                    curr.instructions.append(
                        MirInstruction(kind="READ", target=root, detail=f"field.{expr.field_name}")
                    )
            return curr

        if etype == "HirBorrow":
            root = self._root_owner_name(expr.inner)
            if root:
                kind = "BORROW_MUT" if expr.mutable else "BORROW_SHARED"
                detail = (
                    f"{expr.inner.name}.{expr.inner.field_name}"
                    if type(expr.inner).__name__ == "HirFieldRef"
                    else root
                )
                curr.instructions.append(MirInstruction(kind=kind, target=root, detail=detail))
            return curr

        if etype == "HirBinary":
            curr = self._lower_expr(expr.left, curr, cfg, consume_owned=False)
            curr = self._lower_expr(expr.right, curr, cfg, consume_owned=False)
            return curr

        if etype == "HirUnary":
            return self._lower_expr(expr.operand, curr, cfg, consume_owned=False)

        if etype == "HirCall":
            if expr.receiver is not None:
                # Method call: borrow &self or &mut self unless consuming (self)
                root = self._root_owner_name(expr.receiver)
                if root:
                    if expr.receiver.ztype.startswith("&mut "):
                        curr.instructions.append(MirInstruction(kind="BORROW_MUT", target=root, detail="method"))
                    elif expr.receiver.ztype.startswith("&"):
                        curr.instructions.append(MirInstruction(kind="BORROW_SHARED", target=root, detail="method"))
                    elif not _is_copy_type(expr.receiver.ztype):
                        curr.instructions.append(MirInstruction(kind="MOVE", target=root, detail="by-value self"))
            for arg in expr.args:
                # Passing an owned non-Copy value into a function moves it
                curr = self._lower_expr(arg, curr, cfg, consume_owned=True)
            return curr

        if etype == "HirNew":
            for arg in expr.args:
                curr = self._lower_expr(arg, curr, cfg, consume_owned=True)
            return curr

        if etype == "HirMatch":
            curr = self._lower_expr(expr.scrutinee, curr, cfg, consume_owned=False)
            for arm in expr.arms:
                curr = self._lower_expr(arm.body, curr, cfg, consume_owned=consume_owned)
            return curr

        return curr


# =====================================================================
# 3. Borrow Checker (ZS001 through ZS006)
# =====================================================================

@dataclass
class VarBorrowState:
    ztype: str
    mutable: bool = False
    moved: bool = False
    partially_moved_fields: Set[str] = field(default_factory=set)
    shared_borrows: int = 0
    mut_borrowed: bool = False
    dropped: bool = False


class ZMirBorrowChecker:
    def __init__(self, verbosity: str = "detailed"):
        self.verbosity = verbosity
        self.diagnostics: List[BorrowDiagnostic] = []

    def check_program(self, hir_program) -> List[BorrowDiagnostic]:
        self.diagnostics = []
        builder = ZMirBuilder()

        for cls in hir_program.classes.values():
            for fn in cls.methods.values():
                cfg = builder.build_function(fn)
                self._check_cfg(cfg)

        return self.diagnostics

    def _check_cfg(self, cfg: MirFunctionCfg) -> None:
        initial_state: Dict[str, VarBorrowState] = {}
        visited_states: Dict[str, Dict[str, Tuple[bool, int, bool, bool]]] = {}
        queue: List[Tuple[str, Dict[str, VarBorrowState]]] = [(cfg.entry_block, initial_state)]

        while queue:
            bid, state = queue.pop(0)
            block = cfg.blocks.get(bid)
            if not block:
                continue

            # Avoid infinite loops while still exploring new state transitions
            prev_snap = visited_states.get(bid)
            curr_snap = {k: (v.moved, v.shared_borrows, v.mut_borrowed, v.dropped) for k, v in state.items()}
            if prev_snap == curr_snap:
                continue
            visited_states[bid] = curr_snap

            working = {
                k: VarBorrowState(
                    ztype=v.ztype,
                    mutable=v.mutable,
                    moved=v.moved,
                    partially_moved_fields=set(v.partially_moved_fields),
                    shared_borrows=v.shared_borrows,
                    mut_borrowed=v.mut_borrowed,
                    dropped=v.dropped,
                )
                for k, v in state.items()
            }

            for ins in block.instructions:
                self._apply_instruction(ins, working, cfg.name, bid)

            for succ_id in block.successors:
                queue.append((succ_id, working))

    def _apply_instruction(
        self,
        ins: MirInstruction,
        state: Dict[str, VarBorrowState],
        fn_name: str,
        block_id: str,
    ) -> None:
        var = ins.target

        if ins.kind == "BIND":
            is_mut = "mut" in ins.detail and not ins.detail.startswith("&")
            state[var] = VarBorrowState(ztype=ins.detail, mutable=is_mut)
            return

        if ins.kind == "SCOPE_EXIT":
            st = state.get(var)
            if st and not st.dropped and not st.moved and not _is_copy_type(st.ztype) and not st.ztype.startswith("&"):
                if st.shared_borrows > 0 or st.mut_borrowed:
                    self.diagnostics.append(
                        BorrowDiagnostic(
                            code="ZS004",
                            title="Borrow Outlives Owner",
                            what=f"`{var}` is freed at scope exit while an active borrow still references it.",
                            why=f"Destroying `{var}` at `}}` would leave active reference(s) pointing to freed CPU memory.",
                            fix=f"Ensure borrows of `{var}` end before `}}`, or declare `{var}` in an outer scope.",
                            function_name=fn_name,
                            block_id=block_id,
                        )
                    )
                st.dropped = True
            return

        if ins.kind == "DROP":
            st = state.get(var)
            if st:
                st.dropped = True
            return

        st = state.get(var)
        if not st:
            return

        if ins.kind == "MOVE":
            if st.moved or st.dropped:
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS001",
                        title="Use After Move",
                        what=f"Cannot move `{var}` again because its ownership was already moved or dropped.",
                        why="Transferring ownership twice or moving freed memory would cause a double-free or dangling pointer.",
                        fix=f"Borrow `&{var}` instead of moving, or call `{var}.clone()` if you need another owned copy.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )
                return
            if st.shared_borrows > 0 or st.mut_borrowed:
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS002",
                        title="Mutate While Borrowed",
                        what=f"Cannot move `{var}` while it is actively borrowed.",
                        why="Moving an actively borrowed value invalidates existing references.",
                        fix=f"Finish using borrows of `{var}` before moving ownership.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )
            st.moved = True

        elif ins.kind == "FIELD_MOVE":
            field_name = ins.detail.split(":", 1)[0]
            if st.moved or st.dropped:
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS001",
                        title="Use After Move",
                        what=f"Cannot move field `{field_name}` from `{var}` after `{var}` was already moved.",
                        why="The parent object no longer owns its heap memory.",
                        fix=f"Borrow `&{var}.{field_name}` or use `.clone()`.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )
                return
            st.partially_moved_fields.add(field_name)

        elif ins.kind == "READ":
            if st.moved or st.dropped:
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS001",
                        title="Use After Move",
                        what=f"Cannot read `{var}` after its ownership was moved or dropped.",
                        why="Reading moved or freed heap memory would access invalid data.",
                        fix=f"Pass `&{var}` to borrow without taking ownership, or use `{var}.clone()`.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )
                return
            if ins.detail.startswith("field."):
                fname = ins.detail.removeprefix("field.")
                if fname in st.partially_moved_fields:
                    self.diagnostics.append(
                        BorrowDiagnostic(
                            code="ZS006",
                            title="Partial Move of Class Field",
                            what=f"Cannot read `{var}.{fname}` because ownership of field `{fname}` was moved out.",
                            why="Moving a field leaves the parent object partially uninitialized/invalid.",
                            fix=f"Borrow `&{var}.{fname}` or clone `{var}.{fname}.clone()` instead of moving it.",
                            function_name=fn_name,
                            block_id=block_id,
                        )
                    )
                    return
            if st.mut_borrowed:
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS002",
                        title="Mutate While Borrowed",
                        what=f"Cannot read `{var}` while an exclusive `&mut` borrow is active.",
                        why="An active `&mut` reference may be mid-update, so reading could observe inconsistent state.",
                        fix=f"Finish using the `&mut` borrow of `{var}` before reading `{var}`.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )

        elif ins.kind == "BORROW_SHARED":
            if st.moved or st.dropped:
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS001",
                        title="Use After Move",
                        what=f"Cannot create shared borrow `&{var}` after `{var}` was moved or dropped.",
                        why="Borrowing a moved or freed value creates a dangling reference.",
                        fix=f"Ensure `{var}` still owns its value and has not gone out of scope.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )
                return
            if st.mut_borrowed:
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS002",
                        title="Mutate While Borrowed",
                        what=f"Cannot create shared borrow `&{var}` while `{var}` has an active `&mut` borrow.",
                        why="Zsharp does not allow shared (`&`) and mutable (`&mut`) borrows to overlap.",
                        fix=f"Finish using the `&mut` borrow of `{var}` before taking `&{var}`.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )
                return
            st.shared_borrows += 1

        elif ins.kind == "BORROW_MUT":
            if st.moved or st.dropped:
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS001",
                        title="Use After Move",
                        what=f"Cannot create mutable borrow `&mut {var}` after `{var}` was moved or dropped.",
                        why="Mutably borrowing moved or freed memory is unsafe.",
                        fix=f"Ensure `{var}` is valid and owned before creating `&mut {var}`.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )
                return
            if st.mut_borrowed:
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS003",
                        title="Multiple Mutable Borrows",
                        what=f"Cannot create a second `&mut` borrow of `{var}` while one is already active.",
                        why="Allowing two simultaneous `&mut` borrows risks aliasing conflicts and data races.",
                        fix=f"Finish using the first `&mut` borrow of `{var}` before creating another.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )
                return
            if st.shared_borrows > 0:
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS002",
                        title="Mutate While Borrowed",
                        what=f"Cannot borrow `{var}` as `&mut` while `{st.shared_borrows}` shared borrow(s) are active.",
                        why="Mutating or taking `&mut` while `&` references exist can invalidate those references.",
                        fix=f"Finish reading through active `&` borrows of `{var}` before taking `&mut {var}`.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )
                return
            st.mut_borrowed = True

        elif ins.kind == "MUTATE":
            if st.moved or st.dropped:
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS001",
                        title="Use After Move",
                        what=f"Cannot mutate `{var}` after its ownership was moved or dropped.",
                        why="Writing to moved or freed memory is a memory-safety violation.",
                        fix=f"Declare a fresh `var {var}` if you need a new value.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )
                return
            if not st.mutable and not st.ztype.startswith("&mut "):
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS005",
                        title="Mutate Immutable Binding",
                        what=f"Cannot mutate `{var}` because it is immutable (`let` or shared `&`).",
                        why="Zsharp bindings are immutable by default unless declared with `var` or `&mut`.",
                        fix=f"Change `let {var}` to `var {var}` or pass a `&mut` reference.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )
                return
            if st.shared_borrows > 0:
                self.diagnostics.append(
                    BorrowDiagnostic(
                        code="ZS002",
                        title="Mutate While Borrowed",
                        what=f"Cannot mutate `{var}` while shared borrow(s) (`&`) are still active.",
                        why="Mutating while shared borrows exist can reallocate or invalidate active references.",
                        fix=f"Use active borrows of `{var}` first, or `.clone()` the borrowed value.",
                        function_name=fn_name,
                        block_id=block_id,
                    )
                )


def format_diagnostics_json(diags: List[BorrowDiagnostic]) -> str:
    return json.dumps([d.to_dict() for d in diags], indent=2)