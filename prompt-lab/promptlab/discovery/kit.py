"""The exercise as configured for one course (spec sections 8 and 11): which catalogue, which
database, which questions, which limits. Teams' designs are folders under discovery/teams/.

    discovery/config.yaml         this file's settings; the committed one uses the synthetic catalogue
    discovery/teams/<team>/       a team's design
    discovery/baseline, reference the naive design and a good one
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

from .. import HELDBACK_ENV, LAB_ROOT, heldback_dir
from ..config import ModelConfig
from ..harness_adapter import Limits
from ..runner import run_parallel
from ..store import Run, Store
from . import DISCOVERY_DIR, synthetic
from .catalog import Catalog, load_catalog
from .database import SQLiteDatabase
from .questions import Question, load_questions
from .session import Design, load_design, run_discovery_session
from .tools import DesignError, HardLimits, Toolbox

BUILT_IN = ("baseline", "reference")
STARTER = "_starter"


class DatabaseConfig(BaseModel):
    kind: Literal["synthetic", "sqlite", "postgres"] = "synthetic"
    path: str = ""                       # sqlite: the file, relative to the config file
    url_env: str = "DISCOVERY_DATABASE_URL"   # postgres: the environment variable holding the connection URL
    schema_name: str = Field(default="public", alias="schema")   # postgres: the schema the datasets are in


class LimitsConfig(BaseModel):
    max_query_rows: int = Field(default=50, ge=1)
    allow_sample_rows: bool = False
    max_sample_rows: int = Field(default=5, ge=1)
    max_result_chars: int = Field(default=8000, ge=200)
    statement_timeout_s: float = Field(default=30.0, gt=0)


class SessionConfig(BaseModel):
    max_requests: int = Field(default=25, ge=1)
    max_input_tokens: int = Field(default=60_000, ge=1)


class KitConfig(BaseModel):
    catalog: str = "synthetic/catalog.yaml"
    database: DatabaseConfig = DatabaseConfig()
    questions: dict[str, str] = {"practice": "synthetic/practice.yaml", "heldback": "synthetic/heldback.yaml"}
    model: str = "mock-new"              # the one model every team's agent uses
    repeats: int = Field(default=2, ge=1)
    limits: LimitsConfig = LimitsConfig()
    session: SessionConfig = SessionConfig()


class Kit:
    def __init__(self, config: KitConfig, root: Path):
        self.config, self.root = config, Path(root)
        self.catalog: Catalog = load_catalog(self.root / config.catalog)
        self.hard_limits = HardLimits(**config.limits.model_dump())
        self.limits = Limits(config.session.max_requests, config.session.max_input_tokens)
        self._database = None

    @property
    def database(self):
        if self._database is None:
            if self.config.database.kind == "postgres":
                from .database_postgres import PostgresDatabase
                url = os.environ.get(self.config.database.url_env, "")
                if not url:
                    raise DesignError(f"set {self.config.database.url_env} to the database's connection URL "
                                      "(a read-only role; never put the URL in a file here)")
                self._database = PostgresDatabase(url, blocked=self.catalog.blocked(),
                                                  timeout_s=self.hard_limits.statement_timeout_s,
                                                  schema=self.config.database.schema_name)
                return self._database
            if self.config.database.kind == "synthetic":
                path = LAB_ROOT / "data" / "discovery-synthetic.db"
                if not path.is_file():
                    synthetic.build().write_database(path)
            else:
                path = self.root / self.config.database.path
            self._database = SQLiteDatabase(path, blocked=self.catalog.blocked(),
                                            timeout_s=self.hard_limits.statement_timeout_s)
        return self._database

    def question_sets(self) -> list[str]:
        return sorted(self.config.questions)

    def question_path(self, name: str) -> Path:
        """Where a question set is read from: the held-back set comes from the instructor's folder when one is set."""
        if name not in self.config.questions:
            raise DesignError(f"there is no question set '{name}' (have: {', '.join(self.question_sets())})")
        folder = heldback_dir("discovery") if name == "heldback" else None
        return folder / "heldback.yaml" if folder else self.root / self.config.questions[name]

    def questions(self, name: str) -> list[Question]:
        path = self.question_path(name)
        if not path.is_file():
            where = f" (looked in {HELDBACK_ENV})" if name == "heldback" and heldback_dir("discovery") else ""
            raise DesignError(f"the '{name}' questions are not on this machine yet ({path.name}){where}. "
                              "The instructor hands them out for the scored run.")
        return load_questions(path)

    def design_folder(self, team: str) -> Path:
        return self.root / team if team in BUILT_IN else self.root / "teams" / team

    def design(self, team: str) -> Design:
        return load_design(self.design_folder(team))

    def check(self, design: Design) -> Toolbox:
        """Build the tools once, so a design that breaks a limit or names an unknown dataset fails now."""
        try:
            return Toolbox(self.catalog.with_notes(design.notes), design.settings, self.database,
                           self.hard_limits, design.hooks)
        except ValueError as err:
            raise DesignError(str(err)) from None

    def new_team(self, team: str) -> Path:
        if not team.replace("-", "").replace("_", "").isalnum() or team.startswith("_") or team in BUILT_IN:
            raise DesignError("a team name is letters, digits, hyphens and underscores, and not baseline or reference")
        target = self.root / "teams" / team
        if target.exists():
            raise DesignError(f"{target} already exists")
        shutil.copytree(self.root / "teams" / STARTER, target)
        return target


def load_kit(path: Path | None = None) -> Kit:
    path = Path(path) if path else DISCOVERY_DIR / "config.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return Kit(KitConfig.model_validate(data), path.parent)


def profile_for(question_set: str) -> str:
    return f"discovery:{question_set}"


def run_team(kit: Kit, team: str, question_set: str, model: ModelConfig, store: Store, *, repeats: int | None = None,
             workers: int = 2, on_run: Callable[[Run], None] | None = None, backend=None) -> list[Run]:
    """Run a team's design on every question of a set, `repeats` times each.

    The team's earlier runs on this set are replaced: a score always describes one design.
    """
    design = kit.design(team)
    kit.check(design)
    questions = kit.questions(question_set)
    profile = profile_for(question_set)
    store.delete_runs(profile=profile, variant=design.name)
    jobs = [(lambda q=q, rep=rep: run_discovery_session(
                q, design, model, kit.catalog, kit.database, hard_limits=kit.hard_limits, limits=kit.limits,
                repeat=rep, profile=profile, store=store, backend=backend))
            for q in questions for rep in range(1, (repeats or kit.config.repeats) + 1)]
    return run_parallel(jobs, workers=workers, on_done=on_run)
