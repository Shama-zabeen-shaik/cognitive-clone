"""Standalone real-time BLE Heart Rate reader.

Connects directly to a BLE device advertising the standard Bluetooth
SIG Heart Rate Service (0x180D) and prints live bpm readings from the
Heart Rate Measurement characteristic (0x2A37) as they arrive.

This is a standalone diagnostic/dev tool, deliberately kept separate
from apps/watch-ingestion's WatchAdapter interface (see
apps/watch-ingestion/src/real_watch_adapter_stub.py) — it talks to a
documented, standard BLE GATT service, not the undocumented WRD6100
debug-board protocol, so it doesn't carry the same "verified tooling
not available" caveat. It has not been wired into the watch-ingestion
pipeline.

Requires: bleak (`pip install bleak`)

Usage:
    python scripts/ble_heart_rate_reader.py            # scan and prompt
    python scripts/ble_heart_rate_reader.py AA:BB:CC:DD:EE:FF   # connect directly
"""
from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timezone

from bleak import BleakClient, BleakScanner

HEART_RATE_SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
HEART_RATE_MEASUREMENT_CHAR_UUID = "00002a37-0000-1000-8000-00805f9b34fb"


def decode_heart_rate_measurement(data: bytes) -> dict:
    """Decode a Heart Rate Measurement characteristic payload per the
    Bluetooth SIG Heart Rate Service spec (GSS, HRS_v1.0)."""
    flags = data[0]
    hr_is_uint16 = bool(flags & 0x01)
    sensor_contact_supported = bool(flags & 0x04)
    sensor_contact_detected = bool(flags & 0x02)

    offset = 1
    if hr_is_uint16:
        bpm = int.from_bytes(data[offset : offset + 2], byteorder="little")
        offset += 2
    else:
        bpm = data[offset]
        offset += 1

    return {
        "bpm": bpm,
        "sensor_contact_supported": sensor_contact_supported,
        "sensor_contact_detected": sensor_contact_detected,
    }


async def find_heart_rate_device(timeout: float = 10.0):
    print(f"Scanning for BLE devices advertising Heart Rate Service ({timeout:.0f}s)...")
    devices = await BleakScanner.discover(timeout=timeout, return_adv=True)
    candidates = []
    for device, adv in devices.values():
        if HEART_RATE_SERVICE_UUID in [uuid.lower() for uuid in adv.service_uuids]:
            candidates.append(device)

    if not candidates:
        print("No devices advertising the Heart Rate Service were found.")
        print("Make sure the watch is on-wrist, an activity is running if required,")
        print("and 'Broadcast Heart Rate' (or equivalent) is enabled on the watch.")
        return None

    if len(candidates) == 1:
        return candidates[0]

    print("Multiple candidates found:")
    for i, device in enumerate(candidates):
        print(f"  [{i}] {device.name or 'Unknown'} ({device.address})")
    choice = input("Select device index: ").strip()
    return candidates[int(choice)]


async def stream_heart_rate(address: str) -> None:
    def on_notify(_characteristic, data: bytearray) -> None:
        decoded = decode_heart_rate_measurement(bytes(data))
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        contact_note = ""
        if decoded["sensor_contact_supported"] and not decoded["sensor_contact_detected"]:
            contact_note = "  (no skin contact detected)"
        print(f"[{timestamp}] {decoded['bpm']} bpm{contact_note}")

    async with BleakClient(address) as client:
        print(f"Connected to {address}. Subscribing to Heart Rate Measurement notifications...")
        await client.start_notify(HEART_RATE_MEASUREMENT_CHAR_UUID, on_notify)
        print("Streaming live heart rate. Press Ctrl+C to stop.")
        try:
            while True:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            pass
        finally:
            await client.stop_notify(HEART_RATE_MEASUREMENT_CHAR_UUID)


async def main() -> None:
    if len(sys.argv) > 1:
        address = sys.argv[1]
    else:
        device = await find_heart_rate_device()
        if device is None:
            sys.exit(1)
        address = device.address

    try:
        await stream_heart_rate(address)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    asyncio.run(main())
