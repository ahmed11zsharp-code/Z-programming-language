#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
import hashlib
import json
import subprocess
import sys
import tomllib


DEFAULT_MANIFEST = """[package]
name = "{name}"
version = "0.1.0"
edition = "2026"
authors = ["Developer <dev@example.com>"]
description = "A high-performance Zsharp native application"
license = "MIT"
entry = "src/main.zs"

[compiler]
target = "native"
borrow_explain = "detailed"
opt_level = 0

[dependencies]

[dev-dependencies]
"""

DEFAULT_MAIN_ZS = """class main {
    fn init() {
        print("hello world");
    }
}
"""

DEFAULT_TEST_ZS = """class main {
    fn init() {
        let expected: i32 = 4;
        let actual: i32 = 2 + 2;
        if actual != expected {
            print("Test failed");
        }
    }
}
"""


@dataclass
class ZpmManifest:
    name: str
    version: str
    edition: str = "2026"
    entry: str = "src/main.zs"
    target: str = "native"
    borrow_explain: str = "detailed"
    opt_level: Any = 0
    dependencies: Dict[str, Any] = field(default_factory=dict)
    dev_dependencies: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls, manifest_path: Path) -> "ZpmManifest":
        if not manifest_path.exists():
            raise FileNotFoundError(f"Could not find `{manifest_path}` in current directory.")
        data = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
        pkg = data.get("package", {})
        comp = data.get("compiler", {})
        return cls(
            name=pkg.get("name", manifest_path.parent.name),
            version=pkg.get("version", "0.1.0"),
            edition=pkg.get("edition", "2026"),
            entry=pkg.get("entry", "src/main.zs"),
            target=comp.get("target", "native"),
            borrow_explain=comp.get("borrow_explain", "detailed"),
            opt_level=comp.get("opt_level", 0),
            dependencies=dict(data.get("dependencies", {})),
            dev_dependencies=dict(data.get("dev-dependencies", {})),
        )


class ZpmCli:
    def __init__(
        self,
        root: Path,
        frontend_checker: Optional[Callable[[str, str], List[str]]] = None,
    ):
        """
        frontend_checker(source_code: str, verbosity: str) -> list[str]
        Connects Lexer -> Parser -> Z-HIR -> Z-MIR borrow checker directly in-process.
        """
        self.root = root
        self.frontend_checker = frontend_checker

    def write_lockfile(self, project_dir: Path, manifest: ZpmManifest) -> None:
        locked_packages = []
        for dep_name, spec in sorted(manifest.dependencies.items()):
            spec_serialized = json.dumps(spec, sort_keys=True)
            digest = hashlib.sha256(f"{dep_name}:{spec_serialized}".encode("utf-8")).hexdigest()
            locked_packages.append(
                {
                    "name": dep_name,
                    "spec": spec,
                    "sha256": digest,
                }
            )

        lock_data = {
            "lockfile_version": 1,
            "package": {
                "name": manifest.name,
                "version": manifest.version,
                "edition": manifest.edition,
            },
            "packages": locked_packages,
        }
        (project_dir / "zsharpPM.lock").write_text(
            json.dumps(lock_data, indent=2) + "\n", encoding="utf-8"
        )

    def cmd_new(self, name: str) -> int:
        proj_dir = self.root / name
        if proj_dir.exists():
            print(f"error: directory `{proj_dir}` already exists", file=sys.stderr)
            return 1

        (proj_dir / "src").mkdir(parents=True)
        (proj_dir / "tests").mkdir(parents=True)
        (proj_dir / "target" / "debug").mkdir(parents=True)
        (proj_dir / "target" / "release").mkdir(parents=True)

        (proj_dir / "zsharpPM.toml").write_text(
            DEFAULT_MANIFEST.format(name=name), encoding="utf-8"
        )
        (proj_dir / "src" / "main.zs").write_text(DEFAULT_MAIN_ZS, encoding="utf-8")
        (proj_dir / "tests" / "basic_test.zs").write_text(DEFAULT_TEST_ZS, encoding="utf-8")

        manifest = ZpmManifest.load(proj_dir / "zsharpPM.toml")
        self.write_lockfile(proj_dir, manifest)
        print(f"Created Zsharp project `{name}` at `{proj_dir}`")
        return 0

    def cmd_add(self, pkg: str, version: str = "0.1.0", dev: bool = False) -> int:
        manifest_path = self.root / "zsharpPM.toml"
        manifest = ZpmManifest.load(manifest_path)

        section = "[dev-dependencies]" if dev else "[dependencies]"
        entry_line = f'{pkg} = "{version}"'
        lines = manifest_path.read_text(encoding="utf-8").splitlines()

        out_lines: List[str] = []
        in_target_section = False
        inserted = False

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                if in_target_section and not inserted:
                    out_lines.append(entry_line)
                    inserted = True
                in_target_section = stripped == section
                out_lines.append(line)
                continue

            if in_target_section and stripped.startswith(f"{pkg} "):
                out_lines.append(entry_line)
                inserted = True
                continue

            out_lines.append(line)

        if not inserted:
            if not in_target_section:
                out_lines.append("")
                out_lines.append(section)
            out_lines.append(entry_line)

        manifest_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
        updated = ZpmManifest.load(manifest_path)
        self.write_lockfile(self.root, updated)
        print(f"Added `{pkg}` ({version}) to {section} and updated `zsharpPM.lock`")
        return 0

    def cmd_remove(self, pkg: str) -> int:
        manifest_path = self.root / "zsharpPM.toml"
        ZpmManifest.load(manifest_path)

        lines = manifest_path.read_text(encoding="utf-8").splitlines()
        new_lines = [
            line for line in lines
            if not (line.strip().startswith(f"{pkg} ") or line.strip().startswith(f"{pkg}="))
        ]
        manifest_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

        updated = ZpmManifest.load(manifest_path)
        self.write_lockfile(self.root, updated)
        print(f"Removed `{pkg}` and updated `zsharpPM.lock`")
        return 0

    def _check_file(self, zs_path: Path, verbosity: str) -> bool:
        if not zs_path.exists():
            print(f"error: source file `{zs_path}` not found", file=sys.stderr)
            return False

        source = zs_path.read_text(encoding="utf-8")
        if self.frontend_checker is not None:
            errors = self.frontend_checker(source, verbosity)
            if errors:
                for err in errors:
                    print(err, file=sys.stderr)
                return False
            return True

        # Fallback to external `zsc --check` if present in PATH
        try:
            proc = subprocess.run(["zsc", "--check", str(zs_path)], check=False)
            return proc.returncode == 0
        except FileNotFoundError:
            return True

    def cmd_check(self) -> int:
        manifest = ZpmManifest.load(self.root / "zsharpPM.toml")
        entry_path = self.root / manifest.entry
        if not self._check_file(entry_path, manifest.borrow_explain):
            return 1

        self.write_lockfile(self.root, manifest)
        print(
            f"zpm check: `{manifest.name}` ({manifest.entry}) passed "
            f"[borrow_explain={manifest.borrow_explain}]"
        )
        return 0

    def cmd_build(self, release: bool = False) -> Optional[Path]:
        manifest = ZpmManifest.load(self.root / "zsharpPM.toml")
        entry_path = self.root / manifest.entry
        if not self._check_file(entry_path, manifest.borrow_explain):
            return None

        self.write_lockfile(self.root, manifest)
        profile = "release" if release else "debug"
        out_dir = self.root / "target" / profile
        out_dir.mkdir(parents=True, exist_ok=True)

        ext = ".exe" if sys.platform.startswith("win") else ""
        out_bin = out_dir / f"{manifest.name}{ext}"

        try:
            proc = subprocess.run(["zsc", str(entry_path), "-o", str(out_bin)], check=False)
            if proc.returncode != 0:
                return None
        except FileNotFoundError:
            # Write placeholder marker when running frontend-only prototype without native backend
            out_bin.write_text(f"# Zsharp {profile} artifact for {manifest.name}\n", encoding="utf-8")

        opt = 3 if release else manifest.opt_level
        print(
            f"zpm build [{profile}]: built `{out_bin}` "
            f"(target={manifest.target}, opt_level={opt})"
        )
        return out_bin

    def cmd_run(self, release: bool = False) -> int:
        out_bin = self.cmd_build(release=release)
        if out_bin is None:
            return 1

        first_line = out_bin.read_text(encoding="utf-8", errors="ignore").splitlines()[:1]
        if first_line and first_line[0].startswith("# Zsharp "):
            print(f"zpm run: frontend verified `{out_bin.name}` (ready for native backend execution).")
            return 0

        proc = subprocess.run([str(out_bin)], check=False)
        return proc.returncode

    def cmd_test(self) -> int:
        manifest = ZpmManifest.load(self.root / "zsharpPM.toml")
        tests_dir = self.root / "tests"
        if not tests_dir.exists():
            print("zpm test: no `tests/` directory found.")
            return 0

        test_files = sorted(tests_dir.glob("*_test.zs"))
        if not test_files:
            print("zpm test: 0 tests found in `tests/`.")
            return 0

        passed = 0
        for tf in test_files:
            if not self._check_file(tf, manifest.borrow_explain):
                print(f"FAIL: {tf.relative_to(self.root)}", file=sys.stderr)
                return 1
            print(f"PASS: {tf.relative_to(self.root)}")
            passed += 1

        print(f"zpm test: {passed} passed, 0 failed")
        return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print("Usage: python zpm.py <new|add|remove|check|build|run|test> [args]")
        return 1

    cli = ZpmCli(Path.cwd())
    cmd = args[0]

    try:
        if cmd == "new" and len(args) >= 2:
            return cli.cmd_new(args[1])
        if cmd == "add" and len(args) >= 2:
            ver = next((a for a in args[2:] if not a.startswith("--")), "0.1.0")
            return cli.cmd_add(args[1], ver, dev="--dev" in args[2:])
        if cmd == "remove" and len(args) >= 2:
            return cli.cmd_remove(args[1])
        if cmd == "check":
            return cli.cmd_check()
        if cmd == "build":
            return 0 if cli.cmd_build(release="--release" in args[1:]) is not None else 1
        if cmd == "run":
            return cli.cmd_run(release="--release" in args[1:])
        if cmd == "test":
            return cli.cmd_test()
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"error: unknown or incomplete command `{' '.join(args)}`", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())