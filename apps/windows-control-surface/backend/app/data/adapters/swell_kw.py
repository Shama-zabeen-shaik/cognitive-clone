"""SWELL-KW dataset adapter.

Does not assume one undocumented column layout: it loads an explicit mapping
config (configs/swell_kw_mapping.yaml by default), inspects the raw CSV
header against it, and fails with a specific, actionable message if a
required mapped column is missing — rather than guessing or silently
producing NaNs for identifiers. See configs/swell_kw_mapping.yaml for the
full documented rationale, in particular why the experimental `Condition`
column is preserved verbatim and only turned into `overload_label` via an
explicit, documented derivation rule (never treated as a self-report).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from app.core.paths import backend_config_dir
from app.data.adapters.base import AdapterResult, DatasetAdapter, DatasetAdapterError, MappingReport


class SwellKwAdapter(DatasetAdapter):
    name = "swell_kw"

    def load(self, source_path: str, mapping_config_path: str | None = None, **kwargs) -> AdapterResult:
        mapping_path = Path(mapping_config_path or backend_config_dir() / "swell_kw_mapping.yaml")
        if not mapping_path.exists():
            raise DatasetAdapterError(
                f"{self.name}: mapping config not found at {mapping_path}. "
                "Provide --adapter-config pointing at a swell_kw_mapping.yaml "
                "(see apps/windows-control-surface/backend/configs/swell_kw_mapping.yaml for the template)."
            )
        with open(mapping_path, encoding="utf-8") as fh:
            mapping = yaml.safe_load(fh)

        try:
            read_csv_options = mapping.get("read_csv", {})
            raw = pd.read_csv(source_path, **read_csv_options)
        except FileNotFoundError as e:
            raise DatasetAdapterError(f"Dataset file not found: {source_path}") from e

        report = MappingReport(adapter_name=self.name, source_path=source_path)

        required_columns: dict[str, str] = mapping.get("required_columns", {})
        missing = [
            (canonical, src) for canonical, src in required_columns.items() if src not in raw.columns
        ]
        if missing:
            missing_desc = ", ".join(f"'{src}' (for {canonical})" for canonical, src in missing)
            raise DatasetAdapterError(
                f"{self.name}: required column(s) missing from {source_path}: {missing_desc}. "
                f"Raw CSV header was: {list(raw.columns)}. "
                f"Update {mapping_path} to match your actual SWELL-KW export header."
            )

        condition_col = mapping.get("condition_column")
        if condition_col and condition_col not in raw.columns:
            raise DatasetAdapterError(
                f"{self.name}: configured condition_column '{condition_col}' not found in dataset header."
            )

        out = pd.DataFrame(index=raw.index)
        out["participant_id"] = raw[required_columns["participant_id"]].astype(str)
        session_columns = mapping.get("session_id_columns")
        if session_columns:
            missing_session_column = next((column for column in session_columns if column not in raw.columns), None)
            if missing_session_column:
                raise DatasetAdapterError(
                    f"{self.name}: configured session_id column '{missing_session_column}' not found in dataset header."
                )
            out["session_id"] = raw[session_columns].astype(str).agg("-".join, axis=1)
        else:
            out["session_id"] = raw[required_columns["session_id"]].astype(str)
        timestamp_format = mapping.get("timestamp_format")
        out["window_start"] = pd.to_datetime(
            raw[required_columns["timestamp"]], format=timestamp_format, utc=True, errors="coerce"
        )
        out["window_end"] = out["window_start"]
        out["source_mode"] = "recorded"
        out["schema_version"] = self.schema.version
        report.mapped_fields.update(
            {
                "participant_id": required_columns["participant_id"],
                "session_id": required_columns["session_id"],
                "window_start": required_columns["timestamp"],
                "window_end": required_columns["timestamp"],
            }
        )

        # Preserve the experimental condition verbatim (never itself used as
        # a "self-reported stress" value).
        out["_swell_condition_raw"] = raw[condition_col] if condition_col else pd.NA

        feature_columns: dict[str, str | dict[str, Any]] = mapping.get("feature_columns", {})
        for canonical, specification in feature_columns.items():
            try:
                values, description = self._derive_feature(raw, specification)
                out[canonical] = values
                report.mapped_fields[canonical] = description
            except KeyError as exc:
                out[canonical] = pd.NA
                report.unavailable_fields.append(canonical)
                report.warnings.append(
                    f"Configured source column '{exc.args[0]}' for '{canonical}' was not found; "
                    "marked unavailable."
                )

        for canonical in mapping.get("unavailable_fields", []):
            out[canonical] = pd.NA
            report.unavailable_fields.append(canonical)

        # Explicit, documented label derivation from the experimental
        # condition — not a silent relabeling of a self-report column.
        label_rules = mapping.get("label_derivation", {})
        condition_values = mapping.get("condition_values", {})
        value_to_key = {v: k for k, v in condition_values.items()}
        condition_key = out["_swell_condition_raw"].map(value_to_key)

        for label_name, rule in label_rules.items():
            if not rule:
                out[label_name] = pd.NA
                report.unavailable_fields.append(label_name)
                continue
            positive = set(rule.get("positive_conditions", []))
            negative = set(rule.get("negative_conditions", []))

            def _derive(key, positive=positive, negative=negative):
                if key in positive:
                    return 1
                if key in negative:
                    return 0
                return pd.NA

            out[label_name] = condition_key.map(_derive)
            report.mapped_fields[label_name] = f"derived_from:{condition_col}"

        out = out.drop(columns=["_swell_condition_raw"])

        for f in self.schema.fields:
            if f.name not in out.columns:
                out[f.name] = pd.NA
                if f.name not in report.unavailable_fields:
                    report.unavailable_fields.append(f.name)

        out = out[[f.name for f in self.schema.fields]]
        report.row_count = len(out)
        return AdapterResult(dataframe=out, mapping_report=report)

    @staticmethod
    def _derive_feature(
        raw: pd.DataFrame, specification: str | dict[str, Any]
    ) -> tuple[pd.Series, str]:
        """Apply a small, declarative and auditable transform.

        Public SWELL-KW exports contain useful pre-computed features, but
        their units do not always match the canonical live schema (for
        example, RMSSD is seconds in the DANS table while the live watch
        contract uses milliseconds).  Keeping the operations in YAML makes
        every conversion visible in the mapping report and model provenance.
        """

        if isinstance(specification, str):
            if specification not in raw.columns:
                raise KeyError(specification)
            return pd.to_numeric(raw[specification], errors="coerce"), specification

        operation = specification.get("operation", "source")
        sources: list[str] = []

        if operation == "source":
            source = specification["source"]
            sources = [source]
            if source not in raw.columns:
                raise KeyError(source)
            values = pd.to_numeric(raw[source], errors="coerce")
        elif operation == "sum":
            sources = list(specification["sources"])
            missing = next((source for source in sources if source not in raw.columns), None)
            if missing:
                raise KeyError(missing)
            values = raw[sources].apply(pd.to_numeric, errors="coerce").sum(axis=1, min_count=1)
        elif operation == "ratio":
            numerator = specification["numerator"]
            denominator = specification["denominator"]
            sources = [numerator, denominator]
            missing = next((source for source in sources if source not in raw.columns), None)
            if missing:
                raise KeyError(missing)
            top = pd.to_numeric(raw[numerator], errors="coerce")
            bottom = pd.to_numeric(raw[denominator], errors="coerce")
            values = top.div(bottom.replace(0, np.nan))
            if "when_denominator_zero" in specification:
                values = values.mask(bottom == 0, float(specification["when_denominator_zero"]))
        elif operation == "zero_activity":
            sources = list(specification["sources"])
            missing = next((source for source in sources if source not in raw.columns), None)
            if missing:
                raise KeyError(missing)
            activity = raw[sources].apply(pd.to_numeric, errors="coerce")
            values = (activity.fillna(0).abs().sum(axis=1) == 0).astype(float)
            values = values.mask(activity.isna().all(axis=1))
        elif operation == "not_null":
            source = specification["source"]
            sources = [source]
            if source not in raw.columns:
                raise KeyError(source)
            values = raw[source].notna().astype(float)
        else:
            raise DatasetAdapterError(f"{SwellKwAdapter.name}: unsupported feature operation '{operation}'.")

        if "invalid_values" in specification:
            values = values.mask(values.isin(specification["invalid_values"]))
        if "absolute_deviation_from" in specification:
            values = (values - float(specification["absolute_deviation_from"])).abs()
        if "scale" in specification:
            values = values * float(specification["scale"])
        if "offset" in specification:
            values = values + float(specification["offset"])
        if "clip" in specification:
            lower, upper = specification["clip"]
            values = values.clip(lower=float(lower), upper=float(upper))

        description = f"{operation}:{','.join(sources)}"
        return values, description
