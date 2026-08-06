"""CLI entry point for the watch ingestion module.

Usage:
    python -m apps.watch-ingestion.src.cli run --scenario stable_focus
    python -m apps.watch-ingestion.src.cli run --scenario rising_load_low_activity
    python -m apps.watch-ingestion.src.cli list-scenarios
    python -m apps.watch-ingestion.src.cli check-readiness
    python -m apps.watch-ingestion.src.cli reset

All simulated output is clearly labeled as such.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import os

# Allow running from repo root
_src_dir = os.path.dirname(__file__)
_backend_root = os.path.join(_src_dir, "..", "..", "windows-control-surface", "backend")
if _backend_root not in sys.path:
    sys.path.insert(0, _backend_root)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
)
logger = logging.getLogger("watch.cli")


def _list_scenarios() -> None:
    from .mock_watch_stream import SCENARIOS
    print("\nAvailable watch mock scenarios:")
    print("-" * 60)
    for name, cfg in sorted(SCENARIOS.items()):
        print(f"  {name:<35} {cfg.description[:60]}")
    print()


def _check_readiness() -> None:
    from .real_watch_adapter_stub import RealWatchAdapterStub
    stub = RealWatchAdapterStub()
    report = stub.readiness_report()
    print("\nWatch Readiness Report")
    print("=" * 60)
    print(json.dumps(report, indent=2))
    print()
    print("NOTE: Real WRD6100 access is not configured until verified tooling is available.")
    print("      Use --scenario mock for demo and testing.")
    print()


async def _run_scenario(
    scenario: str,
    backend_url: str,
    device_id: str,
    seed: int,
) -> None:
    from .mock_watch_stream import MockWatchStream

    print(f"\n[SIMULATED] Starting watch mock scenario: {scenario}")
    print(f"  Backend: {backend_url}")
    print(f"  Device ID: {device_id}")
    print(f"  Source mode: simulated (physical watch NOT connected)")
    print()

    stream = MockWatchStream(
        device_id=device_id,
        device_name="WRD6100 Mock",
        backend_url=backend_url,
        seed=seed,
    )

    try:
        await stream.run_scenario(scenario_name=scenario)
    except KeyboardInterrupt:
        stream.stop()
        print("\n[SIMULATED] Watch mock stream stopped by user.")
    finally:
        metrics = stream.metrics_summary()
        print("\nPerformance metrics (measured, not claimed):")
        print(json.dumps(metrics, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seventh Sense — WRD6100 watch ingestion CLI (simulated)"
    )
    subparsers = parser.add_subparsers(dest="command")

    # run
    run_parser = subparsers.add_parser("run", help="Run a mock watch scenario")
    run_parser.add_argument(
        "--scenario",
        default="stable_focus",
        help="Scenario name (use list-scenarios to see all)",
    )
    run_parser.add_argument(
        "--backend-url",
        default="ws://127.0.0.1:8420/api/v1/devices/watch/ws",
        help="Backend WebSocket URL",
    )
    run_parser.add_argument(
        "--device-id",
        default="watch-wrd6100-demo",
        help="Watch device ID",
    )
    run_parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for deterministic output",
    )

    # list-scenarios
    subparsers.add_parser("list-scenarios", help="List available mock scenarios")

    # check-readiness
    subparsers.add_parser("check-readiness", help="Check real watch hardware readiness")

    # reset
    subparsers.add_parser("reset", help="Reset watch demo state (clears metrics)")

    args = parser.parse_args()

    if args.command == "list-scenarios":
        _list_scenarios()
    elif args.command == "check-readiness":
        _check_readiness()
    elif args.command == "reset":
        print("Watch demo state reset. (No persistent state to clear in this session.)")
    elif args.command == "run":
        asyncio.run(
            _run_scenario(
                scenario=args.scenario,
                backend_url=args.backend_url,
                device_id=args.device_id,
                seed=args.seed,
            )
        )
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
