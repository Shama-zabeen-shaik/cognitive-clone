"""Tests for the RB3 control-command handler."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from command_handler import CommandHandler
from models import Rb3CommandAck, Rb3CommandAckStatus, Rb3ControlCommand, Rb3ControlType


def _make_handler(acks: list):
    return CommandHandler(
        device_id="rb3-test",
        session_id_getter=lambda: "sess-1",
        session_token_getter=lambda: "tok-1",
        ack_sender=lambda ack: acks.append(ack),
    )


class TestPauseResume:
    @pytest.mark.asyncio
    async def test_pause_capture_sets_flag(self):
        acks = []
        handler = _make_handler(acks)
        cmd = Rb3ControlCommand(target_device_id="rb3-test", control_type=Rb3ControlType.pause_capture)
        await handler._handle_async(cmd)
        assert handler.capture_paused is True
        statuses = [a.status for a in acks]
        assert Rb3CommandAckStatus.completed in statuses

    @pytest.mark.asyncio
    async def test_resume_capture_clears_flag(self):
        acks = []
        handler = _make_handler(acks)
        pause_cmd = Rb3ControlCommand(target_device_id="rb3-test", control_type=Rb3ControlType.pause_capture)
        await handler._handle_async(pause_cmd)
        resume_cmd = Rb3ControlCommand(target_device_id="rb3-test", control_type=Rb3ControlType.resume_capture)
        await handler._handle_async(resume_cmd)
        assert handler.capture_paused is False


class TestRecalibrateBaseline:
    @pytest.mark.asyncio
    async def test_recalibrate_invokes_callback(self):
        acks = []
        called = {"count": 0}

        def on_recal():
            called["count"] += 1

        handler = CommandHandler(
            device_id="rb3-test",
            session_id_getter=lambda: "sess-1",
            session_token_getter=lambda: "tok-1",
            ack_sender=lambda ack: acks.append(ack),
            on_recalibrate_baseline=on_recal,
        )
        cmd = Rb3ControlCommand(target_device_id="rb3-test", control_type=Rb3ControlType.recalibrate_baseline)
        await handler._handle_async(cmd)
        assert called["count"] == 1


class TestDeduplication:
    @pytest.mark.asyncio
    async def test_duplicate_command_ignored(self):
        acks = []
        handler = _make_handler(acks)
        cmd = Rb3ControlCommand(
            command_id="cmd-fixed",
            target_device_id="rb3-test",
            control_type=Rb3ControlType.pause_capture,
        )
        await handler._handle_async(cmd)
        ack_count_after_first = len(acks)
        await handler._handle_async(cmd)  # duplicate
        assert len(acks) == ack_count_after_first  # no new acks


class TestExpiry:
    @pytest.mark.asyncio
    async def test_expired_command_rejected(self):
        acks = []
        handler = _make_handler(acks)
        cmd = Rb3ControlCommand(
            target_device_id="rb3-test",
            control_type=Rb3ControlType.pause_capture,
            expires_at=datetime.now(timezone.utc) - timedelta(seconds=10),
        )
        await handler._handle_async(cmd)
        statuses = [a.status for a in acks]
        assert Rb3CommandAckStatus.timed_out in statuses
        assert handler.capture_paused is False


class TestCancel:
    @pytest.mark.asyncio
    async def test_cancel_is_noop_completed(self):
        acks = []
        handler = _make_handler(acks)
        cmd = Rb3ControlCommand(target_device_id="rb3-test", control_type=Rb3ControlType.cancel)
        await handler._handle_async(cmd)
        assert acks[-1].status == Rb3CommandAckStatus.completed
