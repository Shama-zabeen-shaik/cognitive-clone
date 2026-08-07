from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.dashboard import SupportActionRequest
from app.services.support_orchestrator import orchestrate_support


def test_local_dashboard_origin_can_dispatch_support() -> None:
    response = TestClient(app).options(
        "/api/v1/dashboard/support",
        headers={
            "Origin": "http://127.0.0.1:4177",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:4177"


@pytest.mark.asyncio
async def test_guided_support_dispatches_each_available_surface_independently():
    phone = MagicMock()
    phone.dispatch_command = AsyncMock(return_value=SimpleNamespace(command_id="phone-1"))
    watch = MagicMock()
    watch.dispatch_command = AsyncMock(return_value=SimpleNamespace(command_id="watch-1"))
    arduino = MagicMock()
    arduino.enqueue.return_value = {"command_id": "arduino-1"}
    live_state = MagicMock()

    with (
        patch("app.services.support_orchestrator.get_phone_channel", return_value=phone),
        patch("app.services.support_orchestrator.get_watch_channel", return_value=watch),
        patch("app.services.support_orchestrator.get_live_state_service", return_value=live_state),
        patch("app.services.support_orchestrator.get_arduino_channel", return_value=arduino),
    ):
        result = await orchestrate_support(
            SupportActionRequest(mode="guided_breathing", duration_seconds=30, audio_allowed=False)
        )

    assert [(item.target, item.status) for item in result.results] == [
        ("phone", "dispatched"),
        ("watch", "dispatched"),
        ("arduino", "dispatched"),
    ]
    assert result.local_only is True
    live_state.start_manual_support.assert_called_once()
    arduino.enqueue.assert_called_once_with("pixels_state", "breathing")


@pytest.mark.asyncio
async def test_clear_stops_manual_support_and_clears_ambient_output():
    phone = MagicMock()
    phone.dispatch_command = AsyncMock(return_value=SimpleNamespace(command_id="phone-clear"))
    watch = MagicMock()
    watch.dispatch_command = AsyncMock(return_value=SimpleNamespace(command_id="watch-clear"))
    arduino = MagicMock()
    arduino.enqueue.return_value = {"command_id": "arduino-clear"}
    live_state = MagicMock()

    with (
        patch("app.services.support_orchestrator.get_phone_channel", return_value=phone),
        patch("app.services.support_orchestrator.get_watch_channel", return_value=watch),
        patch("app.services.support_orchestrator.get_live_state_service", return_value=live_state),
        patch("app.services.support_orchestrator.get_arduino_channel", return_value=arduino),
    ):
        result = await orchestrate_support(
            SupportActionRequest(mode="clear", duration_seconds=15, audio_allowed=False)
        )

    assert all(item.status == "dispatched" for item in result.results)
    live_state.clear_manual_support.assert_called_once_with()
    arduino.enqueue.assert_called_once_with("outputs_clear", 0)
