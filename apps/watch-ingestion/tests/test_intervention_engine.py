"""Tests for haptic renderer, command handler, and intervention engine."""

from __future__ import annotations

import asyncio
import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, AsyncMock

from haptic_renderer import (
    HapticSimulator,
    HapticTimeline,
    HapticPulse,
    HapticPulseType,
    build_guided_breathing_timeline,
    build_movement_reset_timeline,
    build_timeline_for_intervention,
)
from models import (
    BreathingPattern,
    WatchCommandAck,
    WatchCommandAckStatus,
    WatchInterventionCommand,
    WatchInterventionType,
)


# ---------------------------------------------------------------------------
# Haptic timeline builders
# ---------------------------------------------------------------------------


class TestBreathingTimeline:
    def test_guided_breathing_has_pulses(self):
        pattern = BreathingPattern(inhale_seconds=4.0, exhale_seconds=6.0, cycles=2)
        timeline = build_guided_breathing_timeline(pattern)
        assert len(timeline.pulses) > 0
        assert timeline.intervention_type == WatchInterventionType.guided_breathing

    def test_guided_breathing_no_hold_by_default(self):
        pattern = BreathingPattern(hold_seconds=2.0, allow_breath_hold=False, cycles=1)
        timeline = build_guided_breathing_timeline(pattern)
        labels = [p.label for p in timeline.pulses]
        assert not any("hold" in label for label in labels)

    def test_guided_breathing_with_hold_when_enabled(self):
        pattern = BreathingPattern(hold_seconds=2.0, allow_breath_hold=True, cycles=1)
        timeline = build_guided_breathing_timeline(pattern)
        labels = [p.label for p in timeline.pulses]
        assert any("hold" in label for label in labels)

    def test_timeline_is_labeled_simulated(self):
        pattern = BreathingPattern()
        timeline = build_guided_breathing_timeline(pattern)
        assert timeline.simulated is True
        assert timeline.source_mode == "simulated"
        for pulse in timeline.pulses:
            assert pulse.simulated is True

    def test_movement_reset_timeline(self):
        timeline = build_movement_reset_timeline()
        assert timeline.intervention_type == WatchInterventionType.movement_reset
        assert len(timeline.pulses) > 0

    def test_factory_returns_correct_type(self):
        for itype in [
            WatchInterventionType.guided_breathing,
            WatchInterventionType.movement_reset,
            WatchInterventionType.grounding_reset,
            WatchInterventionType.quiet_check_in,
            WatchInterventionType.recovery_complete,
        ]:
            timeline = build_timeline_for_intervention(itype)
            assert timeline.intervention_type == itype


# ---------------------------------------------------------------------------
# HapticSimulator
# ---------------------------------------------------------------------------


class TestHapticSimulator:
    def test_not_rendering_initially(self):
        sim = HapticSimulator()
        assert sim.is_rendering is False

    @pytest.mark.asyncio
    async def test_render_completes(self):
        sim = HapticSimulator()
        timeline = HapticTimeline(
            intervention_type=WatchInterventionType.quiet_check_in,
            total_duration_ms=100,
            pulses=[HapticPulse(offset_ms=0, pulse_type=HapticPulseType.SHORT, intensity=0.5, label="test")],
        )
        result = await sim.render(timeline)
        assert result is True
        assert sim.is_rendering is False

    @pytest.mark.asyncio
    async def test_render_can_be_cancelled(self):
        sim = HapticSimulator()
        timeline = HapticTimeline(
            intervention_type=WatchInterventionType.guided_breathing,
            total_duration_ms=10_000,
            pulses=[
                HapticPulse(offset_ms=0, pulse_type=HapticPulseType.GENTLE, intensity=0.5, label="start"),
                HapticPulse(offset_ms=5000, pulse_type=HapticPulseType.LONG, intensity=0.5, label="mid"),
            ],
        )

        async def cancel_after_delay():
            await asyncio.sleep(0.05)
            sim.cancel()

        render_task = asyncio.create_task(sim.render(timeline))
        cancel_task = asyncio.create_task(cancel_after_delay())
        result = await render_task
        await cancel_task
        assert result is False

    @pytest.mark.asyncio
    async def test_phase_callback_called(self):
        sim = HapticSimulator()
        phases_seen = []
        timeline = HapticTimeline(
            intervention_type=WatchInterventionType.quiet_check_in,
            total_duration_ms=200,
            pulses=[
                HapticPulse(offset_ms=0, pulse_type=HapticPulseType.SHORT, intensity=0.5, label="phase_a"),
                HapticPulse(offset_ms=100, pulse_type=HapticPulseType.SHORT, intensity=0.5, label="phase_b"),
            ],
        )
        await sim.render(timeline, on_phase=lambda label, offset: phases_seen.append(label))
        assert "phase_a" in phases_seen
        assert "phase_b" in phases_seen

    @pytest.mark.asyncio
    async def test_no_concurrent_rendering(self):
        sim = HapticSimulator()
        timeline = HapticTimeline(
            intervention_type=WatchInterventionType.quiet_check_in,
            total_duration_ms=500,
            pulses=[HapticPulse(offset_ms=0, pulse_type=HapticPulseType.SHORT, intensity=0.5, label="t")],
        )
        # Start first render
        task1 = asyncio.create_task(sim.render(timeline))
        await asyncio.sleep(0.01)
        # Try second render while first is running
        result2 = await sim.render(timeline)
        assert result2 is False  # rejected
        await task1


# ---------------------------------------------------------------------------
# CommandHandler
# ---------------------------------------------------------------------------


class TestCommandHandler:
    def _make_handler(self):
        from command_handler import CommandHandler
        acks = []
        handler = CommandHandler(
            device_id="watch-test",
            session_id_getter=lambda: "session-123",
            session_token_getter=lambda: "token-abc",
            ack_sender=lambda ack: acks.append(ack),
        )
        return handler, acks

    @pytest.mark.asyncio
    async def test_command_accepted_and_started(self):
        handler, acks = self._make_handler()
        cmd = WatchInterventionCommand(
            target_device_id="watch-test",
            intervention_type=WatchInterventionType.quiet_check_in,
            duration_seconds=1,
            intensity=0.5,
        )
        handler.handle_command(cmd)
        await asyncio.sleep(0.2)
        statuses = [a.status for a in acks]
        assert WatchCommandAckStatus.accepted in statuses
        assert WatchCommandAckStatus.started in statuses

    @pytest.mark.asyncio
    async def test_duplicate_command_ignored(self):
        handler, acks = self._make_handler()
        cmd = WatchInterventionCommand(
            target_device_id="watch-test",
            intervention_type=WatchInterventionType.quiet_check_in,
            duration_seconds=1,
            intensity=0.5,
        )
        handler.handle_command(cmd)
        handler.handle_command(cmd)  # duplicate
        await asyncio.sleep(0.2)
        # Only one ACCEPTED
        accepted = [a for a in acks if a.status == WatchCommandAckStatus.accepted]
        assert len(accepted) == 1

    @pytest.mark.asyncio
    async def test_stale_command_rejected(self):
        handler, acks = self._make_handler()
        expired_at = datetime.now(timezone.utc) - timedelta(seconds=10)
        cmd = WatchInterventionCommand(
            target_device_id="watch-test",
            intervention_type=WatchInterventionType.quiet_check_in,
            duration_seconds=1,
            intensity=0.5,
            expires_at=expired_at,
        )
        handler.handle_command(cmd)
        await asyncio.sleep(0.1)
        statuses = [a.status for a in acks]
        assert WatchCommandAckStatus.timed_out in statuses
        assert WatchCommandAckStatus.accepted not in statuses

    @pytest.mark.asyncio
    async def test_snoozed_command_suppressed(self):
        handler, acks = self._make_handler()
        handler.snooze(duration_seconds=300.0)
        cmd = WatchInterventionCommand(
            target_device_id="watch-test",
            intervention_type=WatchInterventionType.quiet_check_in,
            duration_seconds=1,
            intensity=0.5,
        )
        handler.handle_command(cmd)
        await asyncio.sleep(0.1)
        statuses = [a.status for a in acks]
        assert WatchCommandAckStatus.snoozed in statuses
        assert WatchCommandAckStatus.accepted not in statuses

    @pytest.mark.asyncio
    async def test_concurrent_command_rejected(self):
        handler, acks = self._make_handler()
        cmd1 = WatchInterventionCommand(
            target_device_id="watch-test",
            intervention_type=WatchInterventionType.guided_breathing,
            duration_seconds=60,
            intensity=0.5,
        )
        cmd2 = WatchInterventionCommand(
            target_device_id="watch-test",
            intervention_type=WatchInterventionType.movement_reset,
            duration_seconds=5,
            intensity=0.5,
        )
        handler.handle_command(cmd1)
        await asyncio.sleep(0.05)
        handler.handle_command(cmd2)
        await asyncio.sleep(0.1)
        failed = [a for a in acks if a.status == WatchCommandAckStatus.failed]
        assert len(failed) >= 1

    @pytest.mark.asyncio
    async def test_cancel_command_stops_intervention(self):
        handler, acks = self._make_handler()
        cmd = WatchInterventionCommand(
            target_device_id="watch-test",
            intervention_type=WatchInterventionType.guided_breathing,
            duration_seconds=60,
            intensity=0.5,
        )
        handler.handle_command(cmd)
        await asyncio.sleep(0.1)
        # Send cancel
        cancel_cmd = WatchInterventionCommand(
            target_device_id="watch-test",
            intervention_type=WatchInterventionType.cancel,
            duration_seconds=0,
            intensity=0.0,
        )
        handler.handle_command(cancel_cmd)
        await asyncio.sleep(0.2)
        statuses = [a.status for a in acks]
        assert WatchCommandAckStatus.cancelled in statuses

    @pytest.mark.asyncio
    async def test_feedback_submission(self):
        handler, acks = self._make_handler()
        cmd = WatchInterventionCommand(
            target_device_id="watch-test",
            intervention_type=WatchInterventionType.quiet_check_in,
            duration_seconds=1,
            intensity=0.5,
        )
        handler.handle_command(cmd)
        await asyncio.sleep(0.3)
        handler.submit_feedback(cmd.command_id, "helpful")
        await asyncio.sleep(0.1)
        feedback_acks = [a for a in acks if a.user_feedback == "helpful"]
        assert len(feedback_acks) >= 1
