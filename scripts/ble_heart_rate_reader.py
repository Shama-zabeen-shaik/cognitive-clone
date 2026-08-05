"""Standalone real-time BLE fitness data reader.

Connects directly to a BLE device and streams live readings from
whichever standard Bluetooth SIG GATT services it advertises:
- Heart Rate Service (0x180D) / Heart Rate Measurement (0x2A37)
- Running Speed and Cadence Service (0x1814) / RSC Measurement (0x2A53)

This is a standalone diagnostic/dev tool, deliberately kept separate
from apps/watch-ingestion's WatchAdapter interface (see
apps/watch-ingestion/src/real_watch_adapter_stub.py) — it talks to
documented, standard BLE GATT services, not the undocumented WRD6100
debug-board protocol or any vendor-proprietary GATT service, so it
doesn't carry the same "verified tooling not available" caveat. It
has not been wired into the watch-ingestion pipeline.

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

RSC_SERVICE_UUID = "00001814-0000-1000-8000-00805f9b34fb"
RSC_MEASUREMENT_CHAR_UUID = "00002a53-0000-1000-8000-00805f9b34fb"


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


def decode_rsc_measurement(data: bytes) -> dict:
    """Decode an RSC Measurement characteristic payload per the
    Bluetooth SIG Running Speed and Cadence Service spec (RSCS_v1.0).

    Instantaneous Speed is a UINT16 in m/s with a resolution of 1/256,
    Instantaneous Cadence is a UINT8 in RPM (steps per minute).
    """
    flags = data[0]
    stride_length_present = bool(flags & 0x01)
    total_distance_present = bool(flags & 0x02)
    is_running = bool(flags & 0x04)

    offset = 1
    speed_raw = int.from_bytes(data[offset : offset + 2], byteorder="little")
    offset += 2
    speed_mps = speed_raw / 256.0

    cadence_rpm = data[offset]
    offset += 1

    result = {
        "speed_mps": round(speed_mps, 2),
        "cadence_rpm": cadence_rpm,
        "is_running": is_running,
        "stride_length_cm": None,
        "total_distance_m": None,
    }

    if stride_length_present:
        stride_raw = int.from_bytes(data[offset : offset + 2], byteorder="little")
        result["stride_length_cm"] = stride_raw / 100.0
        offset += 2

    if total_distance_present:
        distance_raw = int.from_bytes(data[offset : offset + 4], byteorder="little")
        result["total_distance_m"] = distance_raw / 10.0
        offset += 4

    return result


async def find_fitness_device(timeout: float = 10.0):
    print(f"Scanning for BLE devices advertising Heart Rate or RSC service ({timeout:.0f}s)...")
    devices = await BleakScanner.discover(timeout=timeout, return_adv=True)
    candidates = []
    for device, adv in devices.values():
        service_uuids = [uuid.lower() for uuid in adv.service_uuids]
        if HEART_RATE_SERVICE_UUID in service_uuids or RSC_SERVICE_UUID in service_uuids:
            candidates.append(device)

    if not candidates:
        print("No devices advertising Heart Rate or RSC service were found.")
        print("Make sure the watch is on-wrist/active and any required broadcast")
        print("setting (e.g. 'Broadcast Heart Rate') is enabled on the watch.")
        return None

    if len(candidates) == 1:
        return candidates[0]

    print("Multiple candidates found:")
    for i, device in enumerate(candidates):
        print(f"  [{i}] {device.name or 'Unknown'} ({device.address})")
    choice = input("Select device index: ").strip()
    return candidates[int(choice)]


async def stream_fitness_data(address: str) -> None:
    def on_hr_notify(_characteristic, data: bytearray) -> None:
        decoded = decode_heart_rate_measurement(bytes(data))
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        contact_note = ""
        if decoded["sensor_contact_supported"] and not decoded["sensor_contact_detected"]:
            contact_note = "  (no skin contact detected)"
        print(f"[{timestamp}] HR: {decoded['bpm']} bpm{contact_note}")

    def on_rsc_notify(_characteristic, data: bytearray) -> None:
        decoded = decode_rsc_measurement(bytes(data))
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        extra = ""
        if decoded["total_distance_m"] is not None:
            extra += f"  total_distance={decoded['total_distance_m']}m"
        if decoded["stride_length_cm"] is not None:
            extra += f"  stride={decoded['stride_length_cm']}cm"
        print(
            f"[{timestamp}] RSC: speed={decoded['speed_mps']}m/s "
            f"cadence={decoded['cadence_rpm']}rpm "
            f"running={decoded['is_running']}{extra}"
        )

    async with BleakClient(address) as client:
        print(f"Connected to {address}. Discovering services...")
        service_uuids = {service.uuid.lower() for service in client.services}

        subscribed_any = False
        if HEART_RATE_SERVICE_UUID in service_uuids:
            await client.start_notify(HEART_RATE_MEASUREMENT_CHAR_UUID, on_hr_notify)
            print("Subscribed to Heart Rate Measurement.")
            subscribed_any = True
        if RSC_SERVICE_UUID in service_uuids:
            await client.start_notify(RSC_MEASUREMENT_CHAR_UUID, on_rsc_notify)
            print("Subscribed to RSC Measurement.")
            subscribed_any = True

        if not subscribed_any:
            print("Neither Heart Rate nor RSC service found on this device.")
            return

        print("Streaming live data. Press Ctrl+C to stop.")
        try:
            while True:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            pass
        finally:
            if HEART_RATE_SERVICE_UUID in service_uuids:
                await client.stop_notify(HEART_RATE_MEASUREMENT_CHAR_UUID)
            if RSC_SERVICE_UUID in service_uuids:
                await client.stop_notify(RSC_MEASUREMENT_CHAR_UUID)


async def main() -> None:
    if len(sys.argv) > 1:
        address = sys.argv[1]
    else:
        device = await find_fitness_device()
        if device is None:
            sys.exit(1)
        address = device.address

    try:
        await stream_fitness_data(address)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    asyncio.run(main())
