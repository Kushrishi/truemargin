"""The user guide in docs/guide must match what the package really does.

* Every Python block in the tutorial runs, in order, and prints exactly the text
  block that follows it on the page.
* The quick-start demo output matches ``truemargin demo`` apart from the timing.
* The public names in ``truemargin.__all__`` resolve, are documented in the API
  reference, and ``import truemargin`` does not load the heavy dependencies.
"""

from __future__ import annotations

import contextlib
import io
import re
import subprocess
import sys
from pathlib import Path

import pytest

import truemargin

GUIDE = Path(__file__).resolve().parents[1] / "docs" / "guide"
FENCE = re.compile(r"^```(\w+)\n(.*?)^```$", re.DOTALL | re.MULTILINE)


def _blocks(page: str) -> list[tuple[str, str]]:
    text = (GUIDE / page).read_text(encoding="utf-8")
    return [(lang, body) for lang, body in FENCE.findall(text)]


def _code_with_expected_output(page: str) -> list[tuple[str, str | None]]:
    blocks = _blocks(page)
    pairs = []
    for i, (lang, body) in enumerate(blocks):
        if lang != "python":
            continue
        following = blocks[i + 1] if i + 1 < len(blocks) else None
        expected = following[1] if following and following[0] == "text" else None
        pairs.append((body, expected))
    return pairs


def test_tutorial_runs_and_prints_what_the_page_shows() -> None:
    pairs = _code_with_expected_output("python.md")
    assert len(pairs) >= 4, "the tutorial should have at least four code steps"
    namespace: dict[str, object] = {}
    for step, (code, expected) in enumerate(pairs, start=1):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(compile(code, f"python.md step {step}", "exec"), namespace)
        if expected is not None:
            assert out.getvalue() == expected, f"python.md step {step} printed something else"


@pytest.mark.parametrize("page", ["quickstart.md", "demo.md"])
def test_demo_output_on_the_page_matches_the_command(page: str) -> None:
    from truemargin.demo import run_demo, summary_lines

    shown = next(body for lang, body in _blocks(page) if body.startswith("TrueMargin demo"))
    actual = summary_lines(run_demo())

    def without_timing(lines: list[str]) -> list[str]:
        return [re.sub(r", [\d.]+ s$", "", line) for line in lines]

    assert without_timing(shown.rstrip("\n").split("\n")) == without_timing(actual)


def test_public_names_resolve() -> None:
    assert set(truemargin.__all__) == {"__version__", *truemargin._PUBLIC}
    for name in truemargin.__all__:
        assert getattr(truemargin, name) is not None, name
    assert set(truemargin.__all__) <= set(dir(truemargin))
    with pytest.raises(AttributeError):
        truemargin.not_a_public_name  # noqa: B018


def test_every_public_function_is_in_the_api_reference() -> None:
    api = (GUIDE / "api.md").read_text(encoding="utf-8")
    documented = set(re.findall(r"^::: truemargin\.[\w.]+\.(\w+)$", api, re.MULTILINE))
    public = set(truemargin.__all__) - {"__version__"}
    assert public == documented


def test_import_is_light() -> None:
    code = (
        "import sys, truemargin; "
        "heavy = [m for m in ('SimpleITK', 'scipy', 'matplotlib') if m in sys.modules]; "
        "print(','.join(heavy))"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == ""


def test_guide_pages_are_all_in_the_navigation() -> None:
    nav = (GUIDE.parents[1] / "mkdocs.yml").read_text(encoding="utf-8")
    for page in GUIDE.glob("*.md"):
        assert f": {page.name}" in nav, f"{page.name} is not in mkdocs.yml nav"
