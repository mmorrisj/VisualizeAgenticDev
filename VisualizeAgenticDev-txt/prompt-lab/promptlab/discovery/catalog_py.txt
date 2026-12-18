"""The catalogue (spec sections 3.2 and 11.2): what exists, before and after a team's notes."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel


class Column(BaseModel):
    name: str
    type: str = ""


class Dataset(BaseModel):
    name: str
    description: str = ""          # from the raw catalogue; often thin, missing, or out of date
    rows: int | None = None
    columns: list[Column] = []
    blocked: bool = False          # stays in the catalogue, but may never be queried (spec section 9)
    note: str = ""                 # the team's own note, merged in by Catalog.with_notes


class Catalog(BaseModel):
    datasets: list[Dataset]

    def get(self, name: str) -> Dataset | None:
        wanted = name.strip().lower()
        return next((d for d in self.datasets if d.name.lower() == wanted), None)

    def names(self) -> set[str]:
        return {d.name for d in self.datasets}

    def blocked(self) -> set[str]:
        return {d.name.lower() for d in self.datasets if d.blocked}

    def with_notes(self, notes: dict[str, str]) -> Catalog:
        """A copy with the team's notes attached. A note for a dataset that does not exist is an error:
        a typo there would silently do nothing."""
        unknown = sorted(set(notes) - self.names())
        if unknown:
            raise ValueError(f"notes name datasets that are not in the catalogue: {unknown[:5]}")
        return Catalog(datasets=[d.model_copy(update={"note": str(notes.get(d.name, "")).strip()})
                                 for d in self.datasets])


def load_catalog(path: Path) -> Catalog:
    data = Catalog.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
    names = [d.name.lower() for d in data.datasets]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        raise ValueError(f"duplicate dataset names in {path}: {dupes[:5]}")
    return data
