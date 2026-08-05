"""Loader for the versioned canonical feature schema
(configs/feature_schema.v1.yaml). This is the single source of truth read by
dataset adapters, validation, feature engineering, training, the
`/api/v1/features/schema` endpoint, and docs/data-dictionary.md generation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Literal

import yaml

from app.core.paths import backend_config_dir

Role = Literal["identifier", "input", "label", "metadata"]
Availability = Literal["required", "optional"]


@dataclass(frozen=True)
class FieldSpec:
    name: str
    group: str
    dtype: str
    role: Role
    availability: Availability
    unit: str | None = None
    min: float | None = None
    max: float | None = None
    allowed_values: list[Any] | None = None
    aggregatable: bool = False
    description: str = ""


@dataclass(frozen=True)
class FeatureSchema:
    version: str
    fields: list[FieldSpec] = field(default_factory=list)
    groups: dict[str, dict[str, Any]] = field(default_factory=dict)
    default_training_exclude_groups: list[str] = field(default_factory=list)

    @property
    def by_name(self) -> dict[str, FieldSpec]:
        return {f.name: f for f in self.fields}

    def identifiers(self) -> list[FieldSpec]:
        return [f for f in self.fields if f.role == "identifier"]

    def labels(self) -> list[FieldSpec]:
        return [f for f in self.fields if f.role == "label"]

    def inputs(self, *, exclude_groups: list[str] | None = None) -> list[FieldSpec]:
        exclude = set(exclude_groups or [])
        return [f for f in self.fields if f.role == "input" and f.group not in exclude]

    def default_training_inputs(self) -> list[FieldSpec]:
        return self.inputs(exclude_groups=self.default_training_exclude_groups)

    def required_fields(self) -> list[FieldSpec]:
        return [f for f in self.fields if f.availability == "required"]

    def optional_fields(self) -> list[FieldSpec]:
        return [f for f in self.fields if f.availability == "optional"]

    def fields_for_group(self, group: str) -> list[FieldSpec]:
        return [f for f in self.fields if f.group == group]


def _load_yaml(path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


@lru_cache(maxsize=4)
def load_feature_schema(version: str = "1") -> FeatureSchema:
    path = backend_config_dir() / "feature_schema.v1.yaml"
    raw = _load_yaml(path)
    specs = [
        FieldSpec(
            name=f["name"],
            group=f["group"],
            dtype=f["dtype"],
            role=f["role"],
            availability=f["availability"],
            unit=f.get("unit"),
            min=f.get("min"),
            max=f.get("max"),
            allowed_values=f.get("allowed_values"),
            aggregatable=bool(f.get("aggregatable", False)),
            description=f.get("description", ""),
        )
        for f in raw["fields"]
    ]
    return FeatureSchema(
        version=raw["schema_version"],
        fields=specs,
        groups=raw.get("groups", {}),
        default_training_exclude_groups=raw.get("feature_groups", {}).get(
            "default_training_exclude", []
        ),
    )
