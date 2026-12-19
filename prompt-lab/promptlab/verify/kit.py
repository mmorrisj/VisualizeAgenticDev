"""The exercise as configured for one course: the catalogue, the database, the report sets, the budget.

    verify/config.yaml          the committed one uses the synthetic pack
    verify/teams/<team>/        a team's checks.py
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from .. import HELDBACK_ENV, LAB_ROOT, heldback_dir
from ..discovery.catalog import Catalog, load_catalog
from ..discovery.database import SQLiteDatabase
from ..discovery.kit import DatabaseConfig
from . import VERIFY_DIR, synthetic
from .reports import KeyEntry, Report, load_key, load_reports
from .tools import Budget


BUILT_IN = ("baseline", "reference")


class ReportSet(BaseModel):
    reports: str
    key: str = ""                 # empty: the key is not on this machine


class BudgetConfig(BaseModel):
    model_config = ConfigDict(protected_namespaces=())    # these fields are about the model the checks may ask

    queries: int = 20
    query_rows: int = 50
    model_calls: int = 3
    model_input_tokens: int = 20_000
    wall_seconds: float = 120.0
    statement_timeout_s: float = 30.0


class VerifyConfig(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    catalogs: list[str] = ["../discovery/synthetic/catalog.yaml", "synthetic/catalog.yaml"]
    database: DatabaseConfig = DatabaseConfig()
    reports: dict[str, ReportSet] = {
        "practice": ReportSet(reports="synthetic/practice.yaml", key="synthetic/practice-key.yaml"),
        "heldback": ReportSet(reports="synthetic/heldback.yaml", key="synthetic/heldback-key.yaml"),
    }
    model: str = "mock-new"
    budget: BudgetConfig = BudgetConfig()


class SetupError(ValueError):
    """Something about the course's setup or a team's folder, in words they can act on."""


class VerifyKit:
    def __init__(self, config: VerifyConfig, root: Path, config_path: Path):
        self.config, self.root, self.config_path = config, Path(root), Path(config_path)
        datasets = [d for path in config.catalogs for d in load_catalog(self.root / path).datasets]
        self.catalog = Catalog(datasets=datasets)
        b = config.budget
        self.budget = Budget(b.queries, b.query_rows, b.model_calls, b.model_input_tokens, b.wall_seconds)
        self._database = None

    @property
    def database(self):
        if self._database is None:
            kind = self.config.database.kind
            timeout = self.config.budget.statement_timeout_s
            if kind == "postgres":
                from ..discovery.database_postgres import PostgresDatabase
                url = os.environ.get(self.config.database.url_env, "")
                if not url:
                    raise SetupError(f"set {self.config.database.url_env} to the database's connection URL")
                self._database = PostgresDatabase(url, blocked=self.catalog.blocked(), timeout_s=timeout,
                                                  schema=self.config.database.schema_name)
            else:
                if kind == "synthetic":
                    path = LAB_ROOT / "data" / "verify-synthetic.db"
                    if not path.is_file():
                        synthetic.build().write_database(path)
                else:
                    path = self.root / self.config.database.path
                self._database = SQLiteDatabase(path, blocked=self.catalog.blocked(), timeout_s=timeout)
        return self._database

    def report_sets(self) -> list[str]:
        return sorted(self.config.reports)

    def _set(self, name: str) -> ReportSet:
        if name not in self.config.reports:
            raise SetupError(f"there is no report set '{name}' (have: {', '.join(self.report_sets())})")
        return self.config.reports[name]

    def set_paths(self, name: str) -> tuple[Path, Path | None]:
        """Where a report set and its key are read from: the held-back set comes from the
        instructor's folder when one is set."""
        entry = self._set(name)
        folder = heldback_dir("verify") if name == "heldback" else None
        if folder:
            return folder / "heldback.yaml", folder / "heldback-key.yaml"
        return self.root / entry.reports, (self.root / entry.key if entry.key else None)

    def reports(self, name: str) -> list[Report]:
        path, _ = self.set_paths(name)
        if not path.is_file():
            where = f" (looked in {HELDBACK_ENV})" if name == "heldback" and heldback_dir("verify") else ""
            raise SetupError(f"the '{name}' reports are not on this machine yet ({path.name}){where}")
        return load_reports(path)

    def key(self, name: str) -> dict[str, KeyEntry] | None:
        """The key, or None when it is not on this machine: held-back keys stay with the instructor."""
        _, path = self.set_paths(name)
        return load_key(path) if path and path.is_file() else None

    def team_folder(self, team: str) -> Path:
        return self.root / team if team in BUILT_IN else self.root / "teams" / team

    def checks_path(self, team: str) -> Path:
        path = self.team_folder(team) / "checks.py"
        if not path.is_file():
            raise SetupError(f"there is no {path.relative_to(self.root)}: `verify new --team {team}` creates it")
        return path

    def fingerprint(self, team: str) -> str:
        """Changes whenever the team's checks change, so a result can say which checks produced it."""
        return hashlib.sha256(self.checks_path(team).read_bytes()).hexdigest()[:12]

    def new_team(self, team: str) -> Path:
        if not team.replace("-", "").replace("_", "").isalnum() or team.startswith("_") or team in BUILT_IN:
            raise SetupError("a team name is letters, digits, hyphens and underscores, and not baseline or reference")
        target = self.root / "teams" / team
        if target.exists():
            raise SetupError(f"{target} already exists")
        shutil.copytree(self.root / "teams" / "_starter", target, ignore=shutil.ignore_patterns("__pycache__"))
        return target

    # --- saved runs: what `explain` reads, and (phase V3) what `submit` sends ------------------------
    def results_path(self, team: str, report_set: str) -> Path:
        return self.root / "results" / f"{team}--{report_set}.json"

    def save_results(self, team: str, report_set: str, results: list, model: str | None = None) -> Path:
        path = self.results_path(team, report_set)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"team": team, "report_set": report_set, "fingerprint": self.fingerprint(team),
                                    "model": model or self.config.model, "results": [r.to_dict() for r in results]},
                                   indent=1, default=str), encoding="utf-8")
        return path

    def load_results(self, team: str, report_set: str) -> dict:
        path = self.results_path(team, report_set)
        if not path.is_file():
            raise SetupError(f"{team} has not run the {report_set} reports yet: `verify run --team {team}"
                             + ("" if report_set == "practice" else f" --reports {report_set}") + "`")
        return json.loads(path.read_text(encoding="utf-8"))


def load_kit(path: Path | None = None) -> VerifyKit:
    path = Path(path) if path else VERIFY_DIR / "config.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return VerifyKit(VerifyConfig.model_validate(data), path.parent, path)
