"""TrueMargin command line.

    truemargin demo              synthetic 2-D run with a known answer (about 2 s)
    truemargin check             re-check the saved results listed in the README
    truemargin trust             check the trust report (trust/check.py)
    truemargin --version

``check`` and ``trust`` read the results in a repository checkout. Run them
from the checkout or pass --root. They call the same scripts as the README
commands, so the two cannot disagree.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

from truemargin import __version__

# The README's result checks: (name, script, entry function, arguments).
CHECKS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("phase-a-evidence", "scripts/verify_m6_phase_a_result.py", "run", ("results/m6_phase_a",)),
    ("phase-b-evidence", "scripts/verify_m6_phase_b_result.py", "run", ("results/m6_phase_b",)),
    ("ranking-metrics", "scripts/ranking_metrics.py", "main", (".", "--check")),
    (
        "open-lung-report",
        "scripts/open_lung_report.py",
        "main",
        ("results/open_lung/summary.json", "--check", "--no-figure"),
    ),
    ("open-lung-tre", "scripts/open_lung_tre_summary.py", "main", ("--check",)),
    (
        "open-lung-learned",
        "scripts/open_lung_learned_table.py",
        "main",
        ("results/open_lung_learned", "--check"),
    ),
    ("heldout-results", "scripts/check_heldout_results.py", "main", ()),
)


def _repo_root(explicit: Path | None) -> Path | None:
    """The checkout holding ``scripts/`` and ``results/``, or None."""

    def is_root(path: Path) -> bool:
        return (path / "trust" / "check.py").is_file() and (path / "results").is_dir()

    if explicit is not None:
        return explicit.resolve() if is_root(explicit) else None
    cwd = Path.cwd().resolve()
    for candidate in (cwd, *cwd.parents, Path(__file__).resolve().parents[2]):
        if is_root(candidate):
            return candidate
    return None


def _need_root(args: argparse.Namespace) -> Path:
    root = _repo_root(args.root)
    if root is None:
        problem = (
            f"{args.root} is not a TrueMargin checkout"
            if args.root is not None
            else "no TrueMargin checkout found here; run from a clone of "
            "https://github.com/Kushrishi/truemargin or pass --root"
        )
        print(f"truemargin: error: {problem}", file=sys.stderr)
        raise SystemExit(2)
    return root


def _load(path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"truemargin_cli_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _call(entry: Callable[[list[str]], Any], argv: Sequence[str]) -> tuple[int, str]:
    """Run ``entry(argv)`` with its output captured; return (status, output)."""
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
        try:
            status = entry(list(argv))
        except SystemExit as exc:
            status = exc.code if isinstance(exc.code, int) else 1
        except Exception as exc:  # a checker crashed: report it as a failure
            print(f"{type(exc).__name__}: {exc}")
            status = 1
    return int(status or 0), buffer.getvalue()


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    line = lines[-1] if lines else ""
    return line.removeprefix("OK ")


def cmd_check(args: argparse.Namespace) -> int:
    root = _need_root(args)
    results: list[dict[str, Any]] = []
    with contextlib.chdir(root):
        for name, script, function, argv in CHECKS:
            start = time.perf_counter()
            try:
                entry = getattr(_load(root / script), function)
            except Exception as exc:
                status, output = 1, f"{type(exc).__name__}: {exc}"
            else:
                status, output = _call(entry, argv)
            result: dict[str, Any] = {
                "check": name,
                "command": " ".join(["python", script, *argv]),
                "ok": status == 0,
                "seconds": round(time.perf_counter() - start, 2),
                "message": _last_line(output),
                "output": output,
            }
            results.append(result)
    failed = sum(not r["ok"] for r in results)
    if args.json:
        payload = [{k: v for k, v in r.items() if k != "output"} for r in results]
        print(json.dumps({"ok": failed == 0, "checks": payload}, indent=2))
        return 1 if failed else 0
    for r in results:
        if r["ok"] and args.verbosity < 0:
            continue
        label = "OK  " if r["ok"] else "FAIL"
        print(f"{label} {r['check']:<18} {r['message']}")
        if args.verbosity > 0 or not r["ok"]:
            print(f"     command: {r['command']} ({r['seconds']} s)")
        if args.verbosity > 0 and r["output"].strip():
            for line in r["output"].rstrip().splitlines():
                print(f"     | {line}")
    if args.verbosity >= 0 or failed:
        print(f"{len(results) - failed} of {len(results)} checks passed")
    return 1 if failed else 0


def cmd_trust(args: argparse.Namespace) -> int:
    root = _need_root(args)
    module = _load(root / "trust" / "check.py")
    argv = [flag for flag, on in (("--write", args.write), ("--json", args.json)) if on]
    if args.verbosity < 0 and not args.json:
        status, output = _call(module.main, argv)
        if status != 0:
            print(output.rstrip(), file=sys.stderr)
        return status
    return int(module.main(argv) or 0)


def cmd_demo(args: argparse.Namespace) -> int:
    from truemargin import demo

    try:
        result = demo.run_demo(seed=args.seed)
    except ImportError as exc:
        print(f"truemargin: error: {exc}", file=sys.stderr)
        return 2
    figure = demo.write_figure(result, args.figure) if args.figure is not None else None
    if args.json:
        payload = {k: v for k, v in result.items() if not k.startswith("_")}
        payload["figure"] = str(figure) if figure is not None else None
        print(json.dumps(payload, indent=2))
        return 0
    lines = demo.summary_lines(result)
    if args.verbosity < 0:
        lines = lines[-1:]
    print("\n".join(lines))
    if figure is not None and args.verbosity >= 0:
        print(f"  figure: {figure}")
    return 0


def _common() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "-q", "--quiet", action="store_true", default=argparse.SUPPRESS, help="print less"
    )
    common.add_argument(
        "-v", "--verbose", action="store_true", default=argparse.SUPPRESS, help="print more"
    )
    return common


def build_parser() -> argparse.ArgumentParser:
    common = _common()
    parser = argparse.ArgumentParser(
        prog="truemargin",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        parents=[common],
    )
    parser.add_argument("--version", action="version", version=f"truemargin {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    demo = sub.add_parser(
        "demo",
        parents=[common],
        help="synthetic 2-D run with a known answer (about 2 s)",
        description="Warp a synthetic 2-D image by a known deformation, register it with "
        "the ensemble, and report how well the ensemble spread ranks the true error.",
    )
    demo.add_argument("--figure", type=Path, help="also save a PNG figure here")
    demo.add_argument(
        "--seed", type=int, default=0, help="seed for the synthetic image (default 0)"
    )
    demo.add_argument("--json", action="store_true", help="print the summary as JSON")
    demo.set_defaults(func=cmd_demo)

    check = sub.add_parser(
        "check",
        parents=[common],
        help="re-check the saved results listed in the README",
        description="Run the README's result checks, one OK or FAIL line each. "
        "Exit status 0 when all pass, 1 when any fails, 2 on a usage error.",
    )
    check.add_argument("--root", type=Path, help="repository checkout (default: found from here)")
    check.add_argument("--json", action="store_true", help="print the results as JSON")
    check.set_defaults(func=cmd_check)

    trust = sub.add_parser(
        "trust",
        parents=[common],
        help="check the trust report (trust/check.py)",
        description="Check trust/report.json against the result files it cites.",
    )
    trust.add_argument("--root", type=Path, help="repository checkout (default: found from here)")
    trust.add_argument("--json", action="store_true", help="print the resolved report as JSON")
    trust.add_argument("--write", action="store_true", help="rewrite trust/README.md")
    trust.set_defaults(func=cmd_trust)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "func", None) is None:
        parser.print_help()
        return 2
    quiet = getattr(args, "quiet", False)
    verbose = getattr(args, "verbose", False)
    if quiet and verbose:
        parser.error("-q and -v cannot be used together")
    args.verbosity = 1 if verbose else (-1 if quiet else 0)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
