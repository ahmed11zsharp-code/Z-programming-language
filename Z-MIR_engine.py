from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple


@dataclass
class ExecutionResult:
    stdout: List[str] = field(default_factory=list)
    drops: List[str] = field(default_factory=list)
    return_value: Any = None


class ZMirInterpreter:
    """
    Executes a HirProgram directly via its Z-MIR control-flow graph.
    Useful for rapid `v0.1` / `v0.3` execution before native Cranelift/LLVM codegen.
    """

    def __init__(self, print_fn: Optional[Callable[[str], None]] = None):
        self.print_fn = print_fn or print
        self.stdout: List[str] = []
        self.drops: List[str] = []

    def _emit_print(self, text: str) -> None:
        self.stdout.append(text)
        self.print_fn(text)

    def run_main(self, hir_program, mir_builder) -> ExecutionResult:
        self.stdout = []
        self.drops = []

        main_cls = hir_program.classes.get("main")
        if not main_cls or "init" not in main_cls.methods:
            raise RuntimeError("Missing `class main { fn init() }` entry point.")

        init_fn = main_cls.methods["init"]
        cfg = mir_builder.build_function(init_fn)
        ret_val = self._exec_fn_hir(init_fn, hir_program, args=[])

        # Record deterministic drops emitted along the CFG exit
        for block in cfg.blocks.values():
            for var_name in block.drops_on_exit:
                if var_name not in self.drops:
                    self.drops.append(f"drop({var_name})")

        return ExecutionResult(
            stdout=self.stdout,
            drops=self.drops,
            return_value=ret_val,
        )

    def _exec_fn_hir(
        self,
        hir_fn,
        hir_program,
        args: List[Any],
        receiver_env: Optional[Dict[str, Any]] = None,
    ) -> Any:
        env: Dict[str, Any] = dict(receiver_env or {})
        for (p_name, _, _), arg_val in zip(hir_fn.params, args):
            env[p_name] = arg_val

        try:
            _, ret = self._exec_stmts(hir_fn.body, env, hir_program)
            return ret
        except _ReturnSignal as sig:
            return sig.value

    def _exec_stmts(
        self,
        stmts: list,
        env: Dict[str, Any],
        hir_program,
    ) -> Tuple[bool, Any]:
        for stmt in stmts:
            stype = type(stmt).__name__

            if stype == "HirLet":
                val = self._eval_expr(stmt.init, env, hir_program) if stmt.init is not None else None
                env[stmt.name] = val

            elif stype == "HirAssign":
                val = self._eval_expr(stmt.value, env, hir_program)
                target = stmt.target
                if type(target).__name__ == "HirLocal":
                    curr_val = env.get(target.name)
                    if stmt.op == "=":
                        env[target.name] = val
                    elif stmt.op == "+=":
                        env[target.name] = curr_val + val
                    elif stmt.op == "-=":
                        env[target.name] = curr_val - val
                    elif stmt.op == "*=":
                        env[target.name] = curr_val * val
                    elif stmt.op == "/=":
                        env[target.name] = curr_val / val if isinstance(curr_val, float) else curr_val // val
                    elif stmt.op == "%=":
                        env[target.name] = curr_val % val
                elif type(target).__name__ == "HirFieldRef":
                    recv_obj = self._eval_expr(target.receiver, env, hir_program)
                    if isinstance(recv_obj, dict):
                        fields_map = recv_obj.setdefault("__fields__", {})
                        if stmt.op == "=":
                            fields_map[target.field_name] = val
                        elif stmt.op == "+=":
                            fields_map[target.field_name] = fields_map.get(target.field_name, 0) + val
                        elif stmt.op == "-=":
                            fields_map[target.field_name] = fields_map.get(target.field_name, 0) - val

            elif stype == "HirIf":
                cond = bool(self._eval_expr(stmt.condition, env, hir_program))
                branch = stmt.then_stmts if cond else stmt.else_stmts
                self._exec_stmts(branch, dict(env), hir_program)

            elif stype == "HirWhile":
                while bool(self._eval_expr(stmt.condition, env, hir_program)):
                    self._exec_stmts(stmt.body_stmts, dict(env), hir_program)

            elif stype == "HirReturn":
                val = self._eval_expr(stmt.value, env, hir_program) if stmt.value is not None else None
                raise _ReturnSignal(val)

            elif stype == "HirUnsafe":
                self._exec_stmts(stmt.body_stmts, dict(env), hir_program)

            elif stype == "HirExprStmt":
                self._eval_expr(stmt.expr, env, hir_program)

        return False, None

    def _eval_expr(self, expr, env: Dict[str, Any], hir_program) -> Any:
        if expr is None:
            return None
        etype = type(expr).__name__

        if etype == "HirLiteral":
            return expr.value

        if etype == "HirLocal":
            if "::" in expr.name:
                return expr.name
            return env.get(expr.name)

        if etype == "HirFieldRef":
            recv_val = self._eval_expr(expr.receiver, env, hir_program)
            if isinstance(recv_val, dict):
                return recv_val.get("__fields__", {}).get(expr.field_name)
            return None

        if etype == "HirBorrow":
            return self._eval_expr(expr.inner, env, hir_program)

        if etype == "HirUnary":
            val = self._eval_expr(expr.operand, env, hir_program)
            if expr.op == "-":
                return -val
            if expr.op == "!":
                return not bool(val)
            return val

        if etype == "HirBinary":
            left = self._eval_expr(expr.left, env, hir_program)
            right = self._eval_expr(expr.right, env, hir_program)
            op = expr.op
            if op == "+":
                if isinstance(left, str) or isinstance(right, str):
                    return f"{left}{right}"
                return left + right
            if op == "-":
                return left - right
            if op == "*":
                return left * right
            if op == "/":
                return left / right if isinstance(left, float) or isinstance(right, float) else left // right
            if op == "%":
                return left % right
            if op == "==":
                return left == right
            if op == "!=":
                return left != right
            if op == "<":
                return left < right
            if op == ">":
                return left > right
            if op == "<=":
                return left <= right
            if op == ">=":
                return left >= right
            if op == "&&":
                return bool(left) and bool(right)
            if op == "||":
                return bool(left) or bool(right)

        if etype == "HirNew":
            arg_vals = [self._eval_expr(a, env, hir_program) for a in expr.args]
            base_type = expr.type_name.split("<", 1)[0]
            obj: Dict[str, Any] = {"__class__": base_type, "__fields__": {}}
            cls_hir = hir_program.classes.get(base_type)
            if cls_hir and "init" in cls_hir.methods:
                init_fn = cls_hir.methods["init"]
                # Bind 'self' to the new object instance
                call_env = {"self": obj}
                for (p_name, _, _), a_val in zip(init_fn.params, arg_vals):
                    if p_name != "self":
                        call_env[p_name] = a_val
                try:
                    self._exec_stmts(init_fn.body, call_env, hir_program)
                except _ReturnSignal:
                    pass
            return obj

        if etype == "HirCall":
            arg_vals = [self._eval_expr(a, env, hir_program) for a in expr.args]
            if expr.callee == "print":
                rendered = " ".join(str(v) for v in arg_vals)
                self._emit_print(rendered)
                return None

            if expr.receiver is not None and "::" in expr.callee:
                cls_name, method_name = expr.callee.split("::", 1)
                recv_obj = self._eval_expr(expr.receiver, env, hir_program)
                cls_hir = hir_program.classes.get(cls_name)
                if cls_hir and method_name in cls_hir.methods:
                    method_fn = cls_hir.methods[method_name]
                    return self._exec_fn_hir(
                        method_fn,
                        hir_program,
                        args=arg_vals,
                        receiver_env={"self": recv_obj},
                    )
            return None

        if etype == "HirMatch":
            scrut = self._eval_expr(expr.scrutinee, env, hir_program)
            for arm in expr.arms:
                pat = self._eval_expr(arm.pattern, env, hir_program)
                if pat == scrut or pat == "_":
                    return self._eval_expr(arm.body, env, hir_program)
            return None

        return None


class _ReturnSignal(Exception):
    def __init__(self, value: Any):
        self.value = value