"""Checks on the validation data itself. Formula tests will read the same file."""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]
DATA = tomllib.loads((ROOT / "tests/validation/v0_1.toml").read_text(encoding="utf-8"))
DOC = (ROOT / "docs/validacao/v0.1.md").read_text(encoding="utf-8")


def test_every_example_is_complete():
    for name, example in DATA.items():
        assert example["title"], name
        assert example["clauses"], name
        assert example["input"], name
        assert example["expected"], name


def test_every_example_has_a_worked_calculation():
    documented = {int(n) for n in re.findall(r"^### (\d+)\.", DOC, flags=re.MULTILINE)}
    numbers = {int(name.removeprefix("example_")) for name in DATA}
    assert documented == numbers
