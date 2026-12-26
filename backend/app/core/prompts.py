from functools import lru_cache
from pathlib import Path


@lru_cache
def prompt(name: str) -> str:
    return (
        (Path(__file__).resolve().parents[1] / "prompts" / f"{name}.md").read_text("utf-8").strip()
    )
