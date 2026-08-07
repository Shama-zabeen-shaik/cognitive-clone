"""CLI entry point for the RB3 Vision Context module.

Usage:
    python -m apps.rb3-vision-context.src.cli run --scenario stable_desk_work
    python -m apps.rb3-vision-context.src.cli run --scenario rising_slouch_low_light
    python -m apps.rb3-vision-context.src.cli list-scenarios
    python -m apps.rb3-vision-context.src.cli check-readiness
    python -m apps.rb3-vision-context.src.cli reset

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
logger = logging.getLogger("rb3.cli")


def _list_scenarios() -> None:
    from .mock_rb3_stream import SCENARIOS
    print("\nAvailable RB3 mock scenarios:")
    print("-" * 60)
    for name, cfg in sorted(SCENARIOS.items()):
        print(f"  {name:<35} {cfg.description[:60]}")
    print()


def _check_readiness() -> None:
    from .real_rb3_adapter_stub import RealRb3AdapterStub
    stub = RealRb3AdapterStub()
    report = stub.readiness_report()
    print("\nRB3 Gen 2 Vision Kit Readiness Report")
    print("=" * 60)
    print(json.dumps(report, indent=2))
    print()
    print("NOTE: Real RB3 access is not configured until verified tooling is available.")
    print("      Use --scenario mock for demo and testing.")
    print()


async def _run_scenario(
    scenario: str,
    backend_url: str,
    device_id: str,
    seed: int,
) -> None:
    from .mock_rb3_stream import MockRb3Stream

    print(f"\n[SIMULATED] Starting RB3 mock scenario: {scenario}")
    print(f"  Backend: {backend_url}")
    print(f"  Device ID: {device_id}")
    print(f"  Source mode: simulated (physical RB3 device NOT connected)")
    print(f"  Privacy: no raw frames are ever captured, stored, or transmitted")
    print()

    stream = MockRb3Stream(
        device_id=device_id,
        device_name="RB3 Gen 2 Vision Kit Mock",
        backend_url=backend_url,
        seed=seed,
    )

    try:
        await stream.run_scenario(scenario_name=scenario)
    except KeyboardInterrupt:
        stream.stop()
        print("\n[SIMULATED] RB3 mock stream stopped by user.")
    finally:
        metrics = stream.metrics_summary()
        print("\nPerformance metrics (measured, not claimed):")
        print(json.dumps(metrics, indent=2))


async def _run_live(args: argparse.Namespace) -> None:
    from .real_rb3_adapter import AdbRb3LiveAdapter

    print("\n[LIVE] Starting RB3 Gen 2 USB ADB adapter")
    print(f"  Serial: {args.serial}")
    print(f"  Backend: {args.backend_url}")
    print("  Privacy: frames and pose coordinates remain on-device")
    print("  Output: scalar derived features only\n")

    adapter = AdbRb3LiveAdapter(
        serial=args.serial,
        backend_url=args.backend_url,
        device_id=args.device_id,
        adb_path=args.adb_path,
        camera=args.camera,
        interval_seconds=args.interval,
        max_events=args.max_events,
        pose_enabled=not args.no_pose,
    )
    summary = await adapter.run()
    print("\n[LIVE] RB3 run summary:")
    print(json.dumps(summary, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seventh Sense — RB3 Gen 2 Vision Kit ingestion CLI"
    )
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="Run a mock RB3 scenario")
    run_parser.add_argument(
        "--scenario",
        default="stable_desk_work",
        help="Scenario name (use list-scenarios to see all)",
    )
    run_parser.add_argument(
        "--backend-url",
        default="ws://127.0.0.1:8420/api/v1/devices/rb3/ws",
        help="Backend WebSocket URL",
    )
    run_parser.add_argument(
        "--device-id",
        default="rb3-vision-demo",
        help="RB3 device ID",
    )
    run_parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for deterministic output",
    )

    live_parser = subparsers.add_parser(
        "run-live", help="Run the physical RB3 Gen 2 over USB ADB"
    )
    live_parser.add_argument("--serial", required=True, help="ADB device serial")
    live_parser.add_argument("--adb-path", default=None, help="Path to adb executable")
    live_parser.add_argument(
        "--backend-url",
        default="ws://127.0.0.1:8420/api/v1/devices/rb3/ws",
    )
    live_parser.add_argument("--device-id", default="rb3gen2-live")
    live_parser.add_argument("--camera", type=int, choices=(0, 1), default=0)
    live_parser.add_argument("--interval", type=float, default=1.0)
    live_parser.add_argument("--max-events", type=int, default=0)
    live_parser.add_argument("--no-pose", action="store_true")

    subparsers.add_parser("list-scenarios", help="List available mock scenarios")
    subparsers.add_parser("check-readiness", help="Check real RB3 hardware readiness")
    subparsers.add_parser("reset", help="Reset RB3 demo state (clears metrics)")

    args = parser.parse_args()

    if args.command == "list-scenarios":
        _list_scenarios()
    elif args.command == "check-readiness":
        _check_readiness()
    elif args.command == "reset":
        print("RB3 demo state reset. (No persistent state to clear in this session.)")
    elif args.command == "run":
        asyncio.run(
            _run_scenario(
                scenario=args.scenario,
                backend_url=args.backend_url,
                device_id=args.device_id,
                seed=args.seed,
            )
        )
    elif args.command == "run-live":
        asyncio.run(_run_live(args))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
