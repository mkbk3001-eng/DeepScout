from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.sample import TOPIC


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Plan(Input):
    q: str = Field(min_length=1, max_length=180, examples=[TOPIC])
    source: Literal["demo", "web", "papers", "both"] = "demo"
    terms: str = Field(default="", max_length=800)
    ai: bool = False


class Resume(Input):
    revision: str = Field(min_length=1, max_length=100)
    terms: str | None = Field(default=None, max_length=800)
