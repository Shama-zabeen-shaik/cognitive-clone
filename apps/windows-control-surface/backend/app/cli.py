"""Seventh Sense ML API CLI.

    python -m app.cli validate-data --dataset-path <csv> --adapter <name>
    python -m app.cli train --dataset-path <csv> --adapter <name>
    python -m app.cli evaluate --run-id <run-id>
    python -m app.cli serve
    python -m app.cli simulate --scenario rising_context_switch_overload
    python -m app.cli delete-local-data --confirm
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.data.adapters import ADAPTER_REGISTRY
from app.data.validation import validate_dataset
from app.schemas.feature_schema import load_feature_schema
from app.schemas.models import AlgorithmName, SplitStrategy, TargetName, TrainingRunRequest
from app.storage.db import init_db, session_scope


def cmd_validate_data(args: argparse.Namespace) -> int:
    schema = load_feature_schema()
    adapter_cls = ADAPTER_REGISTRY[args.adapter]
    kwargs = {"mapping_config_path": args.adapter_config} if args.adapter_config else {}
    result = adapter_cls(schema).load(args.dataset_path, **kwargs)
    report = validate_dataset(result.dataframe, schema)
    print(report.human_summary())
    print("\nMapping report:")
    print(json.dumps(result.mapping_report.to_dict(), indent=2, default=str))
    return 0 if report.passed else 1


def cmd_train(args: argparse.Namespace) -> int:
    from app.models import registry
    from app.models.pipeline import run_training_job

    init_db()
    targets = [TargetName(t) for t in args.targets.split(",")] if args.targets else list(TargetName)
    algorithms = [AlgorithmName(a) for a in args.algorithms.split(",")] if args.algorithms else list(AlgorithmName)
    request = TrainingRunRequest(
        dataset_path=args.dataset_path,
        adapter=args.adapter,
        adapter_config_path=args.adapter_config,
        targets=targets,
        algorithms=algorithms,
        split_strategy=SplitStrategy(args.split_strategy),
    )
    with session_scope() as session:
        run_id = registry.create_training_run(session, request.model_dump_json())
    print(f"Started training run {run_id}...")
    run_training_job(run_id, request)
    with session_scope() as session:
        record = registry.get_training_run(session, run_id)
        for line in json.loads(record.log_lines_json):
            print(f"  {line}")
        print(f"\nRun {run_id}: {record.status}")
        if record.error_message:
            print(f"Error: {record.error_message}")
            return 1
    return 0


def cmd_evaluate(args: argparse.Namespace) -> int:
    from app.models import registry

    init_db()
    with session_scope() as session:
        run = registry.get_training_run(session, args.run_id)
        if run is None:
            print(f"Run '{args.run_id}' not found.", file=sys.stderr)
            return 1
        print(f"Run {run.run_id}: {run.status}")
        model_ids = json.loads(run.produced_model_ids_json)
        for model_id in model_ids:
            model = registry.get_model(session, model_id)
            if model is None:
                continue
            m = model.evaluation_metrics
            print(
                f"  {model.model_id} [{model.algorithm}/{model.target}] "
                f"precision={m.precision:.3f} recall={m.recall:.3f} f1={m.f1:.3f} "
                f"pr_auc={m.pr_auc} roc_auc={m.roc_auc} active={model.active}"
            )
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    settings = get_settings()
    uvicorn.run("app.main:app", host=args.host or settings.host, port=args.port or settings.port, reload=args.reload)
    return 0


def cmd_simulate(args: argparse.Namespace) -> int:
    from app.services.live_state import get_live_state_service
    from app.simulation.engine import get_simulation_engine

    init_db()

    async def _run() -> None:
        engine = get_simulation_engine()
        live = get_live_state_service()
        await engine.start(args.scenario, seed=args.seed, speed_multiplier=args.speed_multiplier)
        try:
            while engine.running:
                await asyncio.sleep(2)
                from datetime import datetime

                state = live.recompute(datetime.now(UTC))
                print(
                    f"t={engine.elapsed_seconds:5d}s  load={state.cognitive_load:5.1f}  "
                    f"fatigue={state.fatigue_risk:5.1f}  focus_stability={state.focus_stability:5.1f}  "
                    f"urgency={state.intervention_urgency:5.1f}  label={state.state_label}"
                )
        finally:
            await engine.stop()

    asyncio.run(_run())
    return 0


def cmd_delete_local_data(args: argparse.Namespace) -> int:
    """Local data-deletion command, per the privacy requirement that a
    deletion path must exist (PRIVACY.md, docs/privacy-and-limitations.md)."""
    from app.core.paths import artifacts_dir, reports_dir, sqlite_path

    if not args.confirm:
        print("Refusing to delete without --confirm. This removes the local SQLite DB, "
              "model artifacts, and training reports.")
        return 1
    removed = []
    db_path = sqlite_path()
    if db_path.exists():
        db_path.unlink()
        removed.append(str(db_path))
    for d in (artifacts_dir(), reports_dir()):
        for f in d.glob("*"):
            if f.name != ".gitkeep":
                f.unlink()
                removed.append(str(f))
    print(f"Deleted {len(removed)} local file(s).")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("validate-data", help="Validate a dataset against the canonical feature schema.")
    p.add_argument("--dataset-path", required=True)
    p.add_argument("--adapter", required=True, choices=list(ADAPTER_REGISTRY))
    p.add_argument("--adapter-config", default=None)
    p.set_defaults(func=cmd_validate_data)

    p = sub.add_parser("train", help="Run the full training pipeline and register resulting models.")
    p.add_argument("--dataset-path", required=True)
    p.add_argument("--adapter", required=True, choices=list(ADAPTER_REGISTRY))
    p.add_argument("--adapter-config", default=None)
    p.add_argument("--targets", default=None, help="Comma-separated subset of target names.")
    p.add_argument("--algorithms", default=None, help="Comma-separated subset of algorithm names.")
    p.add_argument("--split-strategy", default="group_by_participant", choices=[s.value for s in SplitStrategy])
    p.set_defaults(func=cmd_train)

    p = sub.add_parser("evaluate", help="Print evaluation metrics for a training run's models.")
    p.add_argument("--run-id", required=True)
    p.set_defaults(func=cmd_evaluate)

    p = sub.add_parser("serve", help="Start the FastAPI server.")
    p.add_argument("--host", default=None)
    p.add_argument("--port", type=int, default=None)
    p.add_argument("--reload", action="store_true")
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("simulate", help="Run a simulation scenario and print live state to the console.")
    p.add_argument("--scenario", required=True)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--speed-multiplier", type=float, default=20.0)
    p.set_defaults(func=cmd_simulate)

    p = sub.add_parser("delete-local-data", help="Delete local SQLite DB and model artifacts.")
    p.add_argument("--confirm", action="store_true")
    p.set_defaults(func=cmd_delete_local_data)

    return parser


def main() -> None:
    configure_logging(get_settings().log_level)
    parser = build_parser()
    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
