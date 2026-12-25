import tomllib
from pathlib import Path

import pytest

DATA_FILE = Path(__file__).parent / "validation/v0_1.toml"


@pytest.fixture(scope="session")
def examples() -> dict:
    """Validation examples of v0.1, by number: ``examples["08"]["expected"]``."""
    data = tomllib.loads(DATA_FILE.read_text(encoding="utf-8"))
    return {name.removeprefix("example_"): example for name, example in data.items()}
