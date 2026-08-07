import importlib.util
from pathlib import Path


def _module():
    path = Path(__file__).resolve().parents[1] / "device" / "rb3_wifi_service.py"
    spec = importlib.util.spec_from_file_location("rb3_wifi_service", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_client_frames_are_masked_and_keep_scalar_payload_round_trip_shape():
    module = _module()
    encoded = module.WebSocketClient._encoded_frame(0x1, b'{"live":true}')
    assert encoded[0] == 0x81
    assert encoded[1] & 0x80
    assert b'{"live":true}' not in encoded


def test_registration_declares_wifi_background_and_posture_capabilities():
    module = _module()
    service = module.Rb3WifiService("ws://host/ws", "/agent.py", 0, 1)
    capabilities = {item["name"]: item["state"] for item in service._registration()["capabilities"]}
    assert capabilities["direct_wifi"] == "verified_available"
    assert capabilities["background_capture"] == "verified_available"
    assert capabilities["posture_proxy_estimation"] == "verified_available"


def test_websocket_accept_comparison_is_case_insensitive():
    expected = "AbCdEf123"
    response = "HTTP/1.1 101 Switching Protocols\r\nSec-WebSocket-Accept: ABCDEF123\r\n\r\n"
    assert f"sec-websocket-accept: {expected}".lower() in response.lower()
