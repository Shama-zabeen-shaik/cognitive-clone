"""Simulated Android phone WebSocket client for end-to-end validation of the
laptop backend's device channel (app/api/devices.py) without physical
hardware. Implements the same wire protocol the real Android app will speak
(docs/protocol/android-device-protocol.md) so it exercises the real server
code path, not a mock.

Usage (from repo root, using the backend's own venv):
    apps/windows-control-surface/backend/.venv/Scripts/python.exe \
        scripts/simulate_phone_client.py --host 127.0.0.1 --port 8420 --scenario full-demo

Scenarios: register, events, duplicate, commands, checkin, offline-sync, full-demo
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

import httpx
import websockets


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


@dataclass
class QueuedEvent:
    event_id: str
    event_type: str
    sequence_number: int
    payload: dict
    timestamp: str = field(default_factory=_now_iso)

    def as_frame(self, device_id: str, session_id: str, session_token: str) -> dict:
        return {
            "type": "event",
            "schemaVersion": "1.0",
            "eventId": self.event_id,
            "eventType": self.event_type,
            "timestamp": self.timestamp,
            "deviceId": device_id,
            "sessionId": session_id,
            "sessionToken": session_token,
            "sequenceNumber": self.sequence_number,
            "source": "android_phone",
            "payload": self.payload,
        }


class SimulatedPhoneClient:
    """Mirrors the Android app's connection lifecycle: register -> stream
    events/heartbeats -> receive & ack commands -> disconnect -> reconnect
    with offline-queue replay. Sequence numbers and unacked events persist
    across reconnects in this process, the same way the Android app's
    Room-backed queue + DataStore sequence counter would survive a real
    disconnect.
    """

    def __init__(self, host: str, port: int, device_id: str | None = None) -> None:
        self.host = host
        self.port = port
        self.device_id = device_id or f"sim-phone-{uuid.uuid4().hex[:8]}"
        self.session_id: str | None = None
        self.session_token: str | None = None
        self._next_sequence = 1
        self._unacked: dict[str, QueuedEvent] = {}
        self._ws = None
        self._recv_task: asyncio.Task | None = None
        self.received_commands: list[dict] = []

    @property
    def http_base(self) -> str:
        return f"http://{self.host}:{self.port}"

    @property
    def ws_url(self) -> str:
        return f"ws://{self.host}:{self.port}/api/v1/devices/phone/ws"

    def fetch_pairing_token(self) -> str:
        resp = httpx.get(f"{self.http_base}/api/v1/devices/pairing-token", timeout=5.0)
        resp.raise_for_status()
        return resp.json()["pairing_token"]

    async def connect_and_register(self) -> dict:
        self._ws = await websockets.connect(self.ws_url)
        pairing_token = self.fetch_pairing_token()
        await self._ws.send(
            json.dumps(
                {
                    "type": "register",
                    "schemaVersion": "1.0",
                    "deviceId": self.device_id,
                    "deviceName": "Simulated Pixel",
                    "manufacturer": "Google",
                    "model": "Pixel-Sim",
                    "androidVersion": "14",
                    "appVersion": "0.0.1-sim",
                    "abi": "arm64-v8a",
                    "connectionMode": "usb_adb",
                    "pairingToken": pairing_token,
                    "capabilities": [
                        {"name": "activity_recognition", "state": "not_yet_validated_on_physical_device"},
                        {"name": "notification_access", "state": "not_yet_validated_on_physical_device"},
                        {"name": "usage_access", "state": "not_yet_validated_on_physical_device"},
                    ],
                }
            )
        )
        ack = json.loads(await self._ws.recv())
        if not ack.get("accepted"):
            raise RuntimeError(f"Registration rejected: {ack.get('reason')}")
        self.session_id = ack["sessionId"]
        self.session_token = ack["sessionToken"]
        self._recv_task = asyncio.create_task(self._receive_loop())
        return ack

    async def _receive_loop(self) -> None:
        assert self._ws is not None
        try:
            async for raw in self._ws:
                frame = json.loads(raw)
                if frame.get("type") == "command":
                    self.received_commands.append(frame)
                elif frame.get("type") == "event_ack" and frame.get("status") == "accepted":
                    self._unacked.pop(frame["eventId"], None)
        except websockets.ConnectionClosed:
            pass

    async def wait_until_acked(self, timeout: float = 3.0) -> None:
        """Poll instead of a fixed sleep — a blind sleep races the background
        receive loop's task scheduling and is flaky under load; polling with
        a generous timeout is both faster in the common case and reliable."""
        elapsed = 0.0
        interval = 0.02
        while self._unacked and elapsed < timeout:
            await asyncio.sleep(interval)
            elapsed += interval
        if self._unacked:
            raise TimeoutError(f"{len(self._unacked)} event(s) still unacked after {timeout}s: {list(self._unacked)}")

    async def wait_until_commands_received(self, count: int, timeout: float = 3.0) -> None:
        elapsed = 0.0
        interval = 0.02
        while len(self.received_commands) < count and elapsed < timeout:
            await asyncio.sleep(interval)
            elapsed += interval
        if len(self.received_commands) < count:
            raise TimeoutError(f"expected {count} command(s), received {len(self.received_commands)} after {timeout}s")

    async def send_event(self, event_type: str, payload: dict) -> QueuedEvent:
        event = QueuedEvent(event_id=str(uuid.uuid4()), event_type=event_type, sequence_number=self._next_sequence, payload=payload)
        self._next_sequence += 1
        self._unacked[event.event_id] = event
        assert self._ws is not None and self.session_id and self.session_token
        await self._ws.send(json.dumps(event.as_frame(self.device_id, self.session_id, self.session_token)))
        return event

    async def resend_event(self, event: QueuedEvent) -> None:
        assert self._ws is not None and self.session_id and self.session_token
        await self._ws.send(json.dumps(event.as_frame(self.device_id, self.session_id, self.session_token)))

    async def send_heartbeat(self) -> None:
        assert self._ws is not None and self.session_id and self.session_token
        await self._ws.send(
            json.dumps(
                {
                    "type": "heartbeat",
                    "deviceId": self.device_id,
                    "sessionId": self.session_id,
                    "sessionToken": self.session_token,
                    "timestamp": _now_iso(),
                    "queueSize": len(self._unacked),
                }
            )
        )

    async def ack_command(self, command_id: str, status: str, detail: str | None = None) -> None:
        assert self._ws is not None
        await self._ws.send(json.dumps({"type": "command_ack", "commandId": command_id, "status": status, "detail": detail}))

    async def replay_unacked(self) -> int:
        pending = list(self._unacked.values())
        for event in pending:
            await self.resend_event(event)
        return len(pending)

    async def disconnect(self) -> None:
        if self._recv_task:
            self._recv_task.cancel()
        if self._ws is not None:
            await self._ws.close()
        self._ws = None
        self.session_id = None
        self.session_token = None

    def dispatch_command(self, command_type: str, payload: dict | None = None) -> dict:
        resp = httpx.post(
            f"{self.http_base}/api/v1/devices/phone/commands",
            json={"commandType": command_type, "payload": payload or {}},
            timeout=5.0,
        )
        resp.raise_for_status()
        return resp.json()

    def command_status(self, command_id: str) -> dict:
        resp = httpx.get(f"{self.http_base}/api/v1/devices/phone/commands/{command_id}", timeout=5.0)
        resp.raise_for_status()
        return resp.json()

    def phone_state(self) -> dict:
        resp = httpx.get(f"{self.http_base}/api/v1/devices/phone/state", timeout=5.0)
        resp.raise_for_status()
        return resp.json()

    def signal_history(self, signal_type: str) -> list[dict]:
        resp = httpx.get(
            f"{self.http_base}/api/v1/signals/history",
            params={"device_id": self.device_id, "signal_type": signal_type},
            timeout=5.0,
        )
        resp.raise_for_status()
        return resp.json()

    async def wait_until_command_status(self, command_id: str, expected: str, timeout: float = 3.0) -> dict:
        elapsed = 0.0
        interval = 0.02
        status = self.command_status(command_id)
        while status["status"] != expected and elapsed < timeout:
            await asyncio.sleep(interval)
            elapsed += interval
            status = self.command_status(command_id)
        if status["status"] != expected:
            raise TimeoutError(f"command {command_id} still '{status['status']}', expected '{expected}' after {timeout}s")
        return status


async def scenario_register(client: SimulatedPhoneClient) -> None:
    ack = await client.connect_and_register()
    print(f"[register] accepted=True session_id={ack['sessionId']}")
    state = client.phone_state()
    assert state["connected"] is True, "phone_state does not show connected after registration"
    print(f"[register] server-side phone_state.connected=True device_id={state['device_id']}")
    await client.disconnect()


async def scenario_events(client: SimulatedPhoneClient) -> None:
    await client.connect_and_register()
    await client.send_event("context.notification_load", {"signal_type": "notification_load_score", "value": 0.35})
    await client.send_event("context.app_switching", {"signal_type": "app_switch_rate", "value": 12.0})
    await client.wait_until_acked()
    print(f"[events] sent 2 events, unacked remaining={len(client._unacked)} (expect 0)")
    assert len(client._unacked) == 0, "events were not acknowledged"
    history = client.signal_history("notification_load_score")
    assert any(h["value"] == 0.35 for h in history), "event not visible in signal history"
    print("[events] confirmed visible in /api/v1/signals/history")
    await client.disconnect()


async def scenario_duplicate(client: SimulatedPhoneClient) -> None:
    await client.connect_and_register()
    event = await client.send_event("context.notification_load", {"signal_type": "duplicate_probe_score", "value": 0.5})
    await client.wait_until_acked()
    await client.resend_event(event)
    await asyncio.sleep(0.2)  # duplicate ack never removes from _unacked (nothing was re-added); just let it settle
    history = client.signal_history("duplicate_probe_score")
    assert len(history) == 1, f"expected exactly 1 row after resending the same eventId, found {len(history)}"
    print(f"[duplicate] resent same eventId twice; signal history still shows exactly {len(history)} row")
    await client.disconnect()


async def scenario_commands(client: SimulatedPhoneClient) -> None:
    await client.connect_and_register()
    dispatch = client.dispatch_command("START_BREATHING")
    command_id = dispatch["command_id"]
    print(f"[commands] laptop dispatched START_BREATHING command_id={command_id}")
    await client.wait_until_commands_received(1)
    received = client.received_commands[0]
    assert received["commandId"] == command_id
    print("[commands] phone received command frame over WS")
    await client.ack_command(command_id, "STARTED")
    await client.wait_until_command_status(command_id, "STARTED")
    await client.ack_command(command_id, "COMPLETED", detail="breathing_cycle_finished")
    status = await client.wait_until_command_status(command_id, "COMPLETED")
    print(f"[commands] round trip complete: status={status['status']} detail={status['detail']}")
    await client.disconnect()


async def scenario_checkin(client: SimulatedPhoneClient) -> None:
    await client.connect_and_register()
    dispatch = client.dispatch_command("REQUEST_CHECKIN")
    command_id = dispatch["command_id"]
    await client.wait_until_commands_received(1)
    print(f"[checkin] laptop requested check-in, command_id={command_id}")
    await client.send_event(
        "checkin.submitted", {"signal_type": "checkin_submitted", "value": 1.0, "focus": "medium", "energy": "medium", "overload": "manageable"}
    )
    await client.wait_until_acked()
    await client.ack_command(command_id, "COMPLETED", detail="checkin_submitted")
    status = await client.wait_until_command_status(command_id, "COMPLETED")
    print(f"[checkin] check-in round trip complete: status={status['status']}")
    await client.disconnect()


async def scenario_offline_sync(client: SimulatedPhoneClient) -> None:
    await client.connect_and_register()
    await client.send_event("context.notification_load", {"signal_type": "notification_load_score", "value": 0.2})
    await client.wait_until_acked()
    assert len(client._unacked) == 0, "event 1 should have been acked before disconnect"

    e2 = QueuedEvent(event_id=str(uuid.uuid4()), event_type="context.app_switching", sequence_number=client._next_sequence, payload={"signal_type": "app_switch_rate", "value": 20.0})
    client._next_sequence += 1
    client._unacked[e2.event_id] = e2  # simulate: generated while offline, never sent
    print(f"[offline-sync] simulating disconnect with 1 unsent event queued locally (seq={e2.sequence_number})")
    await client.disconnect()

    await asyncio.sleep(0.2)
    await client.connect_and_register()
    print(f"[offline-sync] reconnected, new session_id={client.session_id}")
    replayed = await client.replay_unacked()
    print(f"[offline-sync] replayed {replayed} queued event(s)")
    await client.wait_until_acked()
    assert len(client._unacked) == 0, "queued event was not acknowledged after replay"
    history = client.signal_history("app_switch_rate")
    matches = [h for h in history if h["value"] == 20.0]
    assert len(matches) == 1, f"expected the replayed event to land exactly once, found {len(matches)} matching rows"
    print(f"[offline-sync] confirmed replayed event landed exactly once ({len(matches)} matching row)")
    await client.disconnect()


SCENARIOS = {
    "register": scenario_register,
    "events": scenario_events,
    "duplicate": scenario_duplicate,
    "commands": scenario_commands,
    "checkin": scenario_checkin,
    "offline-sync": scenario_offline_sync,
}


async def run_full_demo(client: SimulatedPhoneClient) -> None:
    for name in ("register", "events", "duplicate", "commands", "checkin", "offline-sync"):
        print(f"\n=== scenario: {name} ===")
        await SCENARIOS[name](client)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8420)
    parser.add_argument("--device-id", default=None)
    parser.add_argument("--scenario", choices=[*SCENARIOS.keys(), "full-demo"], default="full-demo")
    args = parser.parse_args()

    client = SimulatedPhoneClient(args.host, args.port, args.device_id)
    try:
        if args.scenario == "full-demo":
            asyncio.run(run_full_demo(client))
        else:
            asyncio.run(SCENARIOS[args.scenario](client))
    except AssertionError as exc:
        print(f"\nVALIDATION FAILED: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"\nERROR: {exc}", file=sys.stderr)
        return 1
    print("\nAll assertions passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
