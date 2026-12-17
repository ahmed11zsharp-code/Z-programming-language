import importlib.util
import json
from pathlib import Path
import re
import sys

def load_module(name: str, filename: str):
    path = Path(__file__).parent / filename
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load module {name} from {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

zsharp = load_module("zsharp", "zsharp.py")
zhir = load_module("zhir", "Z-HIR.py")
zmir = load_module("zmir", "Z-MIR.py")

def check_file(filepath: str):
    source = Path(filepath).read_text(encoding="utf-8")
    diagnostics = []

    try:
        tokens = zsharp.lex_zsharp(source)
        ast_prog = zsharp.ZsharpFullParser(tokens).parse_program()
    except SyntaxError as e:
        msg = str(e)
        match = re.search(r"(\d+):(\d+)", msg)
        line = int(match.group(1)) if match else 1
        col = int(match.group(2)) if match else 1
        diagnostics.append({"line": line, "col": col, "code": "SYNTAX", "message": msg})
        print(json.dumps(diagnostics))
        return

    hir_prog = zhir.ZHirLowerer().lower_program(ast_prog)
    for d in hir_prog.diagnostics:
        diagnostics.append({"line": 1, "col": 1, "code": "Z-HIR", "message": d})

    if not hir_prog.diagnostics:
        checker = zmir.ZMirBorrowChecker(verbosity="detailed")
        for err in checker.check_program(hir_prog):
            line_num = 1
            var_match = re.search(r"`([^`]+)`", err.what)
            if var_match:
                var_name = var_match.group(1)
                for idx, text_line in enumerate(source.splitlines(), start=1):
                    if var_name in text_line:
                        line_num = idx
            diagnostics.append({
                "line": line_num,
                "col": 1,
                "code": err.code,
                "message": err.format_cli("detailed")
            })

    print(json.dumps(diagnostics))

if __name__ == "__main__":
    if len(sys.argv) >= 2:
        check_file(sys.argv[1])
