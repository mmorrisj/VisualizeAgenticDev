"""The exercise as configured for one course: the catalogue, the database, the report sets, the budget.

    verify/config.yaml          the committed one uses the synthetic pack
    verify/teams/<team>/        a team's checks.py
"""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from .. import LAB_ROOT
from ..discovery.catalog import Catalog, load_catalog
from ..discovery.database import SQLiteDatabase
from ..discovery.kit import DatabaseConfig
from . import VERIFY_DIR, synthetic
from .reports import KeyEntry, Report, load_key, load_reports
from .tools import Budget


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

    def reports(self, name: str) -> list[Report]:
        path = self.root / self._set(name).reports
        if not path.is_file():
            raise SetupError(f"the '{name}' reports are not on this machine yet ({path.name})")
        return load_reports(path)

    def key(self, name: str) -> dict[str, KeyEntry] | None:
        """The key, or None when it is not on this machine: held-back keys stay with the instructor."""
        entry = self._set(name)
        path = self.root / entry.key if entry.key else None
        return load_key(path) if path and path.is_file() else None

    def team_folder(self, team: str) -> Path:
        return self.root / team if team in ("baseline", "reference") else self.root / "teams" / team


def load_kit(path: Path | None = None) -> VerifyKit:
    path = Path(path) if path else VERIFY_DIR / "config.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return VerifyKit(VerifyConfig.model_validate(data), path.parent, path)
