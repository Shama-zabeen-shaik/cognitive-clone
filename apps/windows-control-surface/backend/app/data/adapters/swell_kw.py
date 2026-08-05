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
            raw = pd.read_csv(source_path)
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
        out["session_id"] = raw[required_columns["session_id"]].astype(str)
        out["window_start"] = pd.to_datetime(raw[required_columns["timestamp"]], utc=True, errors="coerce")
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

        feature_columns: dict[str, str] = mapping.get("feature_columns", {})
        for canonical, src in feature_columns.items():
            if src in raw.columns:
                out[canonical] = pd.to_numeric(raw[src], errors="coerce")
                report.mapped_fields[canonical] = src
            else:
                out[canonical] = pd.NA
                report.unavailable_fields.append(canonical)
                report.warnings.append(
                    f"Configured column '{src}' for '{canonical}' not found in dataset; marked unavailable."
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
