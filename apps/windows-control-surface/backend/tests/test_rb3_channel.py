"""Tests for the RB3 device channel (backend side).

Mirrors test_watch_channel.py but for the RB3 protocol.
Tests registration, feature event ingestion, heartbeat, command dispatch,
command ack, deduplication, sequence-gap diagnostics, and disconnect.
"""

from __future__ import annotations

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from app.schemas.rb3_protocol import (
    RB3_MOCK_PAIRING_TOKEN,
    Rb3Capability,
    Rb3CapabilityState,
    Rb3CommandAck,
    Rb3CommandAckStatus,
    Rb3CommandDispatchRequest,
    Rb3ControlType,
    Rb3FeatureEvent,
    Rb3Heartbeat,
    Rb3Registration,
    Rb3TransportMode,
)
from app.services.rb3_channel import Rb3DeviceChannel, Rb3NotConnectedError


def _make_channel() -> Rb3DeviceChannel:
    return Rb3DeviceChannel()


def _make_registration(device_id: str = "rb3-test-001") -> Rb3Registration:
    return Rb3Registration(
        device_id=device_id,
        device_name="RB3 Test",
        transport_mode=Rb3TransportMode.mock,
        pairing_token=RB3_MOCK_PAIRING_TOKEN,
        capabilities=[
            Rb3Capability(name="camera_frame_capture", state=Rb3CapabilityState.simulated),
            Rb3Capability(name="ambient_light_estimation", state=Rb3CapabilityState.simulated),
        ],
    )


def _make_feature_event(
    device_id: str = "rb3-test-001",
    session_id: str = "sess-1",
    session_token: str = "tok-1",
    seq: int = 1,
    event_id: str | None = None,
) -> Rb3FeatureEvent:
    return Rb3FeatureEvent(
        device_id=device_id,
        session_id=session_id,
        session_token=session_token,
        sequence_number=seq,
        sample_timestamp=datetime.now(timezone.utc),
        transport_mode=Rb3TransportMode.mock,
        ambient_lux=300.0,
        motion_load=0.1,
        confidence_score=0.9,
        **({"event_id": event_id} if event_id else {}),
    )


class TestRb3Registration:
    @pytest.mark.asyncio
    async def test_registration_accepted_with_valid_token(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.rb3_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            ack = await channel.handle_registration(ws, reg)
        assert ack.accepted is True
        assert ack.session_id is not None
        assert ack.session_token is not None

    @pytest.mark.asyncio
    async def test_registration_rejected_with_wrong_token(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = Rb3Registration(
            device_id="rb3-test",
            device_name="Test",
            transport_mode=Rb3TransportMode.mock,
            pairing_token="wrong-token",
        )
        with patch("app.services.rb3_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            ack = await channel.handle_registration(ws, reg)
        assert ack.accepted is False
        assert ack.reason == "invalid_pairing_token"

    @pytest.mark.asyncio
    async def test_registration_broadcasts_device_state(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.rb3_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(ws, reg)
            mock_hub.broadcast.assert_called_once()
            call_args = mock_hub.broadcast.call_args
            assert call_args[0][0] == "device.state"
            payload = call_args[0][1]
            assert payload["connected"] is True
            assert payload["device_type"] == "rb3_vision"

    @pytest.mark.asyncio
    async def test_mock_transport_sets_simulated_source_mode(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.rb3_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(ws, reg)
        assert channel._source_mode == "simulated"


class TestFeatureEventIngestion:
    @pytest.fixture
    async def registered_channel(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.rb3_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            ack = await channel.handle_registration(ws, reg)
        return channel, ack

    @pytest.mark.asyncio
    async def test_feature_event_accepted(self, registered_channel):
        channel, ack = registered_channel
        event = _make_feature_event(session_id=ack.session_id, session_token=ack.session_token)
        with patch("app.services.rb3_channel.get_live_state_service") as mock_svc:
            mock_svc.return_value.ingest_events = AsyncMock()
            result = await channel.handle_feature_event(event)
        assert result["status"] == "accepted"

    @pytest.mark.asyncio
    async def test_duplicate_event_rejected(self, registered_channel):
        channel, ack = registered_channel
        event = _make_feature_event(
            session_id=ack.session_id, session_token=ack.session_token, event_id="dup-event-001"
        )
        with patch("app.services.rb3_channel.get_live_state_service") as mock_svc:
            mock_svc.return_value.ingest_events = AsyncMock()
            await channel.handle_feature_event(event)
            result2 = await channel.handle_feature_event(event)
        assert result2["status"] == "duplicate"

    @pytest.mark.asyncio
    async def test_unauthorized_event_rejected(self, registered_channel):
        channel, ack = registered_channel
        event = _make_feature_event(session_id="wrong-session", session_token="wrong-token")
        with patch("app.services.rb3_channel.get_live_state_service") as mock_svc:
            mock_svc.return_value.ingest_events = AsyncMock()
            result = await channel.handle_feature_event(event)
        assert result["status"] == "rejected"

    @pytest.mark.asyncio
    async def test_sequence_gap_accepted_for_offline_replay(self, registered_channel):
        channel, ack = registered_channel
        e1 = _make_feature_event(session_id=ack.session_id, session_token=ack.session_token, seq=1)
        e10 = _make_feature_event(session_id=ack.session_id, session_token=ack.session_token, seq=10)
        with patch("app.services.rb3_channel.get_live_state_service") as mock_svc:
            mock_svc.return_value.ingest_events = AsyncMock()
            r1 = await channel.handle_feature_event(e1)
            r10 = await channel.handle_feature_event(e10)
        assert r1["status"] == "accepted"
        assert r10["status"] == "accepted"

    @pytest.mark.asyncio
    async def test_low_confidence_events_skip_derived_signals(self, registered_channel):
        channel, ack = registered_channel
        event = _make_feature_event(session_id=ack.session_id, session_token=ack.session_token)
        event.confidence_score = 0.0
        with patch("app.services.rb3_channel.get_live_state_service") as mock_svc:
            mock_svc.return_value.ingest_events = AsyncMock()
            await channel.handle_feature_event(event)
            call_args = mock_svc.return_value.ingest_events.call_args
            events = call_args[0][0]
            # Only ambient_lux + motion_load should be present (no posture/presence)
            signal_types = [e.signal_type for e in events]
        assert "ambient_lux" in signal_types
        assert "motion_load" in signal_types
        assert "slouch_score_mean" not in signal_types

    @pytest.mark.asyncio
    async def test_environment_context_signals_reach_live_state(self, registered_channel):
        channel, ack = registered_channel
        event = _make_feature_event(session_id=ack.session_id, session_token=ack.session_token)
        event.person_count = 3
        event.other_people_count = 2
        event.person_count_confidence = 0.92
        event.sound_available = True
        event.sound_level_dbfs = -18.0
        event.sound_state = 1
        event.ambient_light_state = -1
        event.sudden_movement_detected = True
        event.posture_state = 2
        event.same_state_duration_seconds = 2701
        event.prolonged_state_detected = True
        with patch("app.services.rb3_channel.get_live_state_service") as mock_svc:
            mock_svc.return_value.ingest_events = AsyncMock()
            await channel.handle_feature_event(event)
            events = mock_svc.return_value.ingest_events.call_args[0][0]
        values = {item.signal_type: item.value for item in events}
        assert values["person_count"] == 3
        assert values["other_people_count"] == 2
        assert values["sound_level_dbfs"] == -18.0
        assert values["sound_state"] == 1
        assert values["ambient_light_state"] == -1
        assert values["sudden_movement_detected"] == 1
        assert values["prolonged_state_detected"] == 1


class TestHeartbeat:
    @pytest.mark.asyncio
    async def test_heartbeat_updates_state(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.rb3_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            ack = await channel.handle_registration(ws, reg)
        hb = Rb3Heartbeat(
            device_id="rb3-test-001",
            session_id=ack.session_id,
            session_token=ack.session_token,
            queue_size=3,
            capture_paused=True,
        )
        await channel.handle_heartbeat(hb)
        assert channel._last_queue_size == 3
        assert channel._capture_paused is True


class TestCommandDispatch:
    @pytest.mark.asyncio
    async def test_dispatch_command_when_connected(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.rb3_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(ws, reg)
        request = Rb3CommandDispatchRequest(control_type=Rb3ControlType.pause_capture)
        command = await channel.dispatch_command(request)
        assert command.command_id is not None
        ws.send_text.assert_called_once()

    @pytest.mark.asyncio
    async def test_dispatch_raises_when_not_connected(self):
        channel = _make_channel()
        request = Rb3CommandDispatchRequest(control_type=Rb3ControlType.pause_capture)
        with pytest.raises(Rb3NotConnectedError):
            await channel.dispatch_command(request)


class TestCommandAck:
    @pytest.mark.asyncio
    async def test_command_ack_broadcasts(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.rb3_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(ws, reg)
            request = Rb3CommandDispatchRequest(control_type=Rb3ControlType.recalibrate_baseline)
            command = await channel.dispatch_command(request)
            ack = Rb3CommandAck(
                command_id=command.command_id,
                device_id="rb3-test-001",
                session_id=channel._session_id,
                session_token=channel._session_token,
                status=Rb3CommandAckStatus.completed,
            )
            await channel.handle_command_ack(ack)
            broadcast_calls = mock_hub.broadcast.call_args_list
            ack_calls = [c for c in broadcast_calls if c[0][0] == "device.command_ack"]
            assert len(ack_calls) >= 1


class TestDisconnect:
    @pytest.mark.asyncio
    async def test_disconnect_clears_state(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration()
        with patch("app.services.rb3_channel.hub") as mock_hub:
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
        with patch("app.services.rb3_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            await channel.handle_registration(ws, reg)
            await channel.disconnect(ws)
            calls = mock_hub.broadcast.call_args_list
            disconnect_calls = [
                c for c in calls
                if c[0][0] == "device.state" and c[0][1].get("connected") is False
            ]
            assert len(disconnect_calls) >= 1


class TestRb3State:
    @pytest.mark.asyncio
    async def test_state_reflects_registration(self):
        channel = _make_channel()
        ws = AsyncMock()
        reg = _make_registration("rb3-state-test")
        with patch("app.services.rb3_channel.hub") as mock_hub:
            mock_hub.broadcast = AsyncMock()
            ack = await channel.handle_registration(ws, reg)
        state = channel.state()
        assert state.connected is True
        assert state.device_id == "rb3-state-test"
        assert state.session_id == ack.session_id
        assert state.transport_mode == Rb3TransportMode.mock
        assert state.source_mode == "simulated"
