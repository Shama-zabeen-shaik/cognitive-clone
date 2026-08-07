"""Tests for the watch device channel (backend side).

Mirrors test_device_channel.py but for the watch protocol.
Tests registration, feature event ingestion, heartbeat, command dispatch,
command ack, deduplication, sequence-gap diagnostics, and disconnect.
"""

from __future__ import annotations

import asyncio
import json
import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from app.schemas.watch_protocol import (
    BreathingPattern,
    WatchCapability,
    WatchCapabilityState,
    WatchCommandAck,
    WatchCommandAckStatus,
    WatchCommandDispatchRequest,
    WatchFeatureEvent,
    WatchHeartbeat,
    WatchInterventionType,
    WatchRegistration,
    WatchTransportMode,
    WATCH_MOCK_PAIRING_TOKEN,
)
from app.services.watch_channel import WatchDeviceChannel, WatchNotConnectedError


def _make_channel() -> WatchDeviceChannel:
    return WatchDeviceChannel()


def _make_registration(device_id: str = "watch-test-001") -> WatchRegistration:
    return WatchRegistration(
        device_id=device_id,
        device_name="WRD6100 Test",
        transport_mode=WatchTransportMode.mock,
        pairing_token=WATCH_MOCK_PAIRING_TOKEN,
        capabilities=[
            WatchCapability(name="accelerometer", state=WatchCapabilityState.simulated),
            WatchCapability(name="heart_rate", state=WatchCapabilityState.simulated),
        ],
    )


def _make_feature_event(
    device_id: str = "watch-test-001",
    session_id: str = "sess-1",
    session_token: str = "tok-1",
    seq: int = 1,
    event_id: str | None = None,
) -> WatchFeatureEvent:
    return WatchFeatureEvent(
        device_id=device_id,
        session_id=session_id,
        session_token=session_token,
        sequence_number=seq,
        sample_timestamp=datetime.now(timezone.utc),
        transport_mode=WatchTransportMode.mock,
        activity_level=0.3,
        hr_trend="stable",
        hr_signal_quality=0.9,
        **({"event_id": event_id} if event_id else {}),
    )


class TestWatchRegistration:
    @pytest.mark.asyncio
    async def test_registration_accepted_with_valid_token(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            ack = await channel.handle_registration(ws, reg)
        assert ack.accepted is True
        assert ack.session_id is not None
        assert ack.session_token is not None

    @pytest.mark.asyncio
    async def test_registration_rejected_with_wrong_token(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = WatchRegistration(
            device_id="watch-test",
            device_name="Test",
            transport_mode=WatchTransportMode.mock,
            pairing_token="wrong-token",
        )
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            ack = await channel.handle_registration(ws, reg)
        assert ack.accepted is False
        assert ack.reason == "invalid_pairing_token"

    @pytest.mark.asyncio
    async def test_registration_broadcasts_device_state(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(ws, reg)
            mock_hub.broadcast.assert_called_once()
            call_args = mock_hub.broadcast.call_args
            assert call_args[0][0] == "device.state"
            payload = call_args[0][1]
            assert payload["connected"] is True
            assert payload["device_type"] == "watch"

    @pytest.mark.asyncio
    async def test_mock_transport_sets_simulated_source_mode(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(ws, reg)
        assert channel._source_mode == "simulated"

    @pytest.mark.asyncio
    async def test_legacy_watch_cannot_replace_commercial_watch(self):
        channel = _make_channel()
        galaxy_socket = AsyncMock()
        legacy_socket = AsyncMock()
        galaxy = WatchRegistration(
            device_id="watch-galaxy-7",
            device_name="Samsung SM-L310",
            transport_mode=WatchTransportMode.direct_backend,
            pairing_token=WATCH_MOCK_PAIRING_TOKEN,
        )
        legacy = WatchRegistration(
            device_id="wrd6100-poc",
            device_name="WRD6100",
            transport_mode=WatchTransportMode.direct_backend,
            pairing_token=WATCH_MOCK_PAIRING_TOKEN,
        )
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            assert (await channel.handle_registration(galaxy_socket, galaxy)).accepted is True
            fallback_ack = await channel.handle_registration(legacy_socket, legacy)
        assert fallback_ack.accepted is False
        assert fallback_ack.reason == "higher_priority_watch_active"
        assert channel._device_id == "watch-galaxy-7"
        legacy_socket.close.assert_not_called()

    @pytest.mark.asyncio
    async def test_commercial_watch_replaces_legacy_watch(self):
        channel = _make_channel()
        legacy_socket = AsyncMock()
        galaxy_socket = AsyncMock()
        legacy = WatchRegistration(
            device_id="wrd6100-poc",
            device_name="WRD6100",
            transport_mode=WatchTransportMode.direct_backend,
            pairing_token=WATCH_MOCK_PAIRING_TOKEN,
        )
        galaxy = WatchRegistration(
            device_id="watch-galaxy-7",
            device_name="Samsung SM-L310",
            transport_mode=WatchTransportMode.direct_backend,
            pairing_token=WATCH_MOCK_PAIRING_TOKEN,
        )
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(legacy_socket, legacy)
            replacement_ack = await channel.handle_registration(galaxy_socket, galaxy)
        assert replacement_ack.accepted is True
        assert channel._device_id == "watch-galaxy-7"
        legacy_socket.close.assert_awaited_once()


class TestFeatureEventIngestion:
    @pytest.fixture
    async def registered_channel(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            ack = await channel.handle_registration(ws, reg)
        return channel, ack

    @pytest.mark.asyncio
    async def test_feature_event_accepted(self, registered_channel):
        channel, ack = registered_channel
        event = _make_feature_event(
            session_id=ack.session_id,
            session_token=ack.session_token,
        )
        with patch("app.services.watch_channel.get_live_state_service") as mock_svc:
            mock_svc.return_value.ingest_events = AsyncMock()
            result = await channel.handle_feature_event(event)
        assert result["status"] == "accepted"

    @pytest.mark.asyncio
    async def test_duplicate_event_rejected(self, registered_channel):
        channel, ack = registered_channel
        event = _make_feature_event(
            session_id=ack.session_id,
            session_token=ack.session_token,
            event_id="dup-event-001",
        )
        with patch("app.services.watch_channel.get_live_state_service") as mock_svc:
            mock_svc.return_value.ingest_events = AsyncMock()
            await channel.handle_feature_event(event)
            result2 = await channel.handle_feature_event(event)
        assert result2["status"] == "duplicate"

    @pytest.mark.asyncio
    async def test_unauthorized_event_rejected(self, registered_channel):
        channel, ack = registered_channel
        event = _make_feature_event(
            session_id="wrong-session",
            session_token="wrong-token",
        )
        with patch("app.services.watch_channel.get_live_state_service") as mock_svc:
            mock_svc.return_value.ingest_events = AsyncMock()
            result = await channel.handle_feature_event(event)
        assert result["status"] == "rejected"

    @pytest.mark.asyncio
    async def test_sequence_gap_accepted_for_offline_replay(self, registered_channel):
        channel, ack = registered_channel
        # Send seq=1
        e1 = _make_feature_event(session_id=ack.session_id, session_token=ack.session_token, seq=1)
        # Skip to seq=10 (gap)
        e10 = _make_feature_event(session_id=ack.session_id, session_token=ack.session_token, seq=10)
        with patch("app.services.watch_channel.get_live_state_service") as mock_svc:
            mock_svc.return_value.ingest_events = AsyncMock()
            r1 = await channel.handle_feature_event(e1)
            r10 = await channel.handle_feature_event(e10)
        assert r1["status"] == "accepted"
        assert r10["status"] == "accepted"  # accepted for offline replay


class TestHeartbeat:
    @pytest.mark.asyncio
    async def test_heartbeat_updates_state(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            ack = await channel.handle_registration(ws, reg)
        hb = WatchHeartbeat(
            device_id="watch-test-001",
            session_id=ack.session_id,
            session_token=ack.session_token,
            queue_size=5,
            battery_level=0.75,
        )
        await channel.handle_heartbeat(hb)
        assert channel._last_queue_size == 5
        assert channel._last_battery_level == 0.75


class TestCommandDispatch:
    @pytest.mark.asyncio
    async def test_dispatch_command_when_connected(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(ws, reg)
        request = WatchCommandDispatchRequest(
            intervention_type=WatchInterventionType.guided_breathing,
            duration_seconds=60,
            intensity=0.5,
        )
        command = await channel.dispatch_command(request)
        assert command.command_id is not None
        ws.send_text.assert_called_once()

    @pytest.mark.asyncio
    async def test_dispatch_raises_when_not_connected(self):
        channel = _make_channel()
        request = WatchCommandDispatchRequest(
            intervention_type=WatchInterventionType.guided_breathing,
        )
        with pytest.raises(WatchNotConnectedError):
            await channel.dispatch_command(request)

    @pytest.mark.asyncio
    async def test_default_breathing_pattern_added(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(ws, reg)
        request = WatchCommandDispatchRequest(
            intervention_type=WatchInterventionType.guided_breathing,
        )
        command = await channel.dispatch_command(request)
        assert command.breathing_pattern is not None
        assert command.breathing_pattern.allow_breath_hold is False


class TestCommandAck:
    @pytest.mark.asyncio
    async def test_command_ack_broadcasts(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(ws, reg)
            request = WatchCommandDispatchRequest(
                intervention_type=WatchInterventionType.quiet_check_in,
            )
            command = await channel.dispatch_command(request)
            ack = WatchCommandAck(
                command_id=command.command_id,
                device_id="watch-test-001",
                session_id=channel._session_id,
                session_token=channel._session_token,
                status=WatchCommandAckStatus.completed,
                user_feedback="helpful",
            )
            await channel.handle_command_ack(ack)
            # Should have broadcast command_ack
            broadcast_calls = mock_hub.broadcast.call_args_list
            ack_calls = [c for c in broadcast_calls if c[0][0] == "device.command_ack"]
            assert len(ack_calls) >= 1


class TestDisconnect:
    @pytest.mark.asyncio
    async def test_disconnect_clears_state(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(ws, reg)
            assert channel.connected is True
            await channel.disconnect(ws)
            assert channel.connected is False

    @pytest.mark.asyncio
    async def test_disconnect_broadcasts_disconnected(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(ws, reg)
            await channel.disconnect(ws)
            calls = mock_hub.broadcast.call_args_list
            disconnect_calls = [
                c for c in calls
                if c[0][0] == "device.state" and c[0][1].get("connected") is False
            ]
            assert len(disconnect_calls) >= 1


class TestWatchState:
    @pytest.mark.asyncio
    async def test_state_reflects_registration(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration("watch-state-test")
        with patch("app.services.watch_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            ack = await channel.handle_registration(ws, reg)
        state = channel.state()
        assert state.connected is True
        assert state.device_id == "watch-state-test"
        assert state.session_id == ack.session_id
        assert state.transport_mode == WatchTransportMode.mock
        assert state.source_mode == "simulated"
