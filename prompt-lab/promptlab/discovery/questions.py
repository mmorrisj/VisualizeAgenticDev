"""Questions with verified answers (spec section 4)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel

Kind = Literal["straightforward", "misleading", "two-datasets", "unanswerable"]


class Trap(BaseModel):
    """A plausible wrong dataset and the wrong value it gives, so the scorer can name the trap."""

    dataset: str
    value: float | None = None
    why: str = ""


class MockSlot(BaseModel):
    query: int = 0                 # index into MockPlan.queries
    right: str | None = None       # None: nothing in the catalogue is right (the unanswerable question)
    trap: str | None = None


class MockPlan(BaseModel):
    """Read only by the mock agent: the searches it tries and what it is choosing between."""

    queries: list[str]
    slots: list[MockSlot]
    trap_sql: str = ""


class Question(BaseModel):
    id: str
    kind: Kind
    text: str
    answer: float | None = None            # None: the right answer is "cannot be answered"
    tolerance: float = 0.0
    datasets: list[list[str]] = []         # every acceptable set of datasets; empty when unanswerable
    traps: list[Trap] = []
    verify_sql: str = ""                   # the instructor's own query; never shown to the agent
    mock: MockPlan | None = None


class QuestionSet(BaseModel):
    questions: list[Question]


def load_questions(path: Path) -> list[Question]:
    data = QuestionSet.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
    ids = [q.id for q in data.questions]
    if len(set(ids)) != len(ids):
        raise ValueError(f"duplicate question ids in {path}")
    return data.questions
