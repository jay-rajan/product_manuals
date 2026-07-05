"""Load prompt templates from the top-level prompts/ folder.

Templates use standard str.format placeholders like {question}.
"""

from functools import lru_cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent.parent.parent / "prompts"


@lru_cache
def _load(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.txt").read_text(encoding="utf-8")


def render(name: str, **kwargs) -> str:
    return _load(name).format(**kwargs)
