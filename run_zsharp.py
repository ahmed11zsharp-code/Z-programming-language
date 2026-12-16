import importlib.util
from pathlib import Path
import sys


def load_module(name: str, filename: str):
    path = Path(__file__).parent / filename
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
      raise ImportError(f"Cannot load module {name!r} from {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # <-- Add this line!
    spec.loader.exec_module(mod)
    return mod


# Load all 4 stages (handles hyphens in Z-HIR.py / Z-MIR.py automatically)
zsharp = load_module("zsharp", "zsharp.py")
zhir = load_module("zhir", "Z-HIR.py")
zmir = load_module("zmir", "Z-MIR.py")
zengine = load_module("zengine", "Z-MIR_engine.py")


def run_file(filepath: str):
  source = Path(filepath).read_text(encoding="utf-8")

  # 1. Lex & Parse
  tokens = zsharp.lex_zsharp(source)
  ast_prog = zsharp.ZsharpFullParser(tokens).parse_program()

  # 2. Lower to Z-HIR
  hir_prog = zhir.ZHirLowerer().lower_program(ast_prog)
  if hir_prog.diagnostics:
    for d in hir_prog.diagnostics:
      print(d, file=sys.stderr)
    sys.exit(1)

  # 3. Borrow Check on Z-MIR
  checker = zmir.ZMirBorrowChecker(verbosity="detailed")
  borrow_errors = checker.check_program(hir_prog)
  if borrow_errors:
    for err in borrow_errors:
      print(err.format_cli("detailed"), file=sys.stderr)
    sys.exit(1)

  # 4. Execute via Z-MIR Interpreter
  builder = zmir.ZMirBuilder()
  interpreter = zengine.ZMirInterpreter()
  result = interpreter.run_main(hir_prog, builder)
  if result.drops:
    print(f"[Memory Debug] Deterministic drops: {', '.join(result.drops)}")


if __name__ == "__main__":
  if len(sys.argv) < 2:
    print("Usage: python run_zsharp.py <file.zs>")
    sys.exit(1)
  run_file(sys.argv[1])
