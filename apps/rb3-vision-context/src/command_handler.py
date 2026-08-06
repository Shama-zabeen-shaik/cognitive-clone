"""RB3 control-command handler — processes privacy/control commands from
the backend.

Implements the command lifecycle:
- ACCEPTED -> STARTED -> COMPLETED / CANCELLED / FAILED / TIMED_OUT
- Expiry-aware (stale commands are rejected)
- Cancellable at any time
- Deduplicated by commandId
- Safe after reconnect (stale commands ignored)

Supported control types (software-only — no invented hardware actuator):
- PAUSE_CAPTURE: stop deriving/emitting features until resumed (privacy
  control the user can trigger from the dashboard)
- RESUME_CAPTURE: resume the capture->derive->discard loop
- RECALIBRATE_BASELINE: reset the BaselineEngine
- CANCEL: cancel any in-flight command

No diagnosis, no medical claims. The backend selects the control action;
this handler executes it and reports status transitions.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Callable, Optional

try:
    from .models import (
        Rb3CommandAck,
        Rb3CommandAckStatus,
        Rb3ControlCommand,
        Rb3ControlType,
    )
except ImportError:
    from models import (  # type: ignore[no-redef]
        Rb3CommandAck,
        Rb3CommandAckStatus,
        Rb3ControlCommand,
        Rb3ControlType,
    )

logger = logging.getLogger(__name__)


class CommandHandler:
    """Processes RB3 control commands from the backend.

    Unlike the watch's intervention commands (which render a multi-second
    haptic timeline), RB3 control commands are near-instantaneous
    state-toggle operations, so there is no "one active command at a time"
    concurrency guard here beyond simple dedup — but the lifecycle
    (ACCEPTED -> STARTED -> COMPLETED) is still fully reported for
    auditability and consistency with the watch/phone patterns.
    """

    def __init__(
        self,
        device_id: str,
        session_id_getter: Callable[[], str | None],
        session_token_getter: Callable[[], str | None],
        ack_sender: Callable[[Rb3CommandAck], None],
        on_pause_capture: Callable[[], None] | None = None,
        on_resume_capture: Callable[[], None] | None = None,
        on_recalibrate_baseline: Callable[[], None] | None = None,
    ) -> None:
        self._device_id = device_id
        self._session_id_getter = session_id_getter
        self._session_token_getter = session_token_getter
        self._ack_sender = ack_sender
        self._on_pause_capture = on_pause_capture
        self._on_resume_capture = on_resume_capture
        self._on_recalibrate_baseline = on_recalibrate_baseline

        self._seen_command_ids: set[str] = set()
        self._capture_paused: bool = False

    # ---- public API ---------------------------------------------------------

    @property
    def capture_paused(self) -> bool:
        return self._capture_paused

    def handle_command(self, command: Rb3ControlCommand) -> None:
        """Dispatch a command from the backend. Non-blocking."""
        asyncio.create_task(self._handle_async(command))

    async def _handle_async(self, command: Rb3ControlCommand) -> None:
        now = datetime.now(timezone.utc)

        if command.control_type == Rb3ControlType.cancel:
            logger.info("RB3: cancel command %s received (no-op — control commands are instantaneous)", command.command_id)
            await self._send_ack(command.command_id, Rb3CommandAckStatus.completed, "no_active_command")
            return

        # Deduplication
        if command.command_id in self._seen_command_ids:
            logger.info("RB3: duplicate command %s ignored", command.command_id)
            return
        self._seen_command_ids.add(command.command_id)

        # Expiry check
        if command.expires_at and now > command.expires_at:
            logger.info(
                "RB3: stale command %s (expired %s) ignored",
                command.command_id,
                command.expires_at.isoformat(),
            )
            await self._send_ack(command.command_id, Rb3CommandAckStatus.timed_out, "command_expired")
            return

        await self._send_ack(command.command_id, Rb3CommandAckStatus.accepted)
        await self._send_ack(command.command_id, Rb3CommandAckStatus.started)

        try:
            if command.control_type == Rb3ControlType.pause_capture:
                self._capture_paused = True
                if self._on_pause_capture:
                    self._on_pause_capture()
                logger.info("[SIMULATED] RB3: capture paused")
            elif command.control_type == Rb3ControlType.resume_capture:
                self._capture_paused = False
                if self._on_resume_capture:
                    self._on_resume_capture()
                logger.info("[SIMULATED] RB3: capture resumed")
            elif command.control_type == Rb3ControlType.recalibrate_baseline:
                if self._on_recalibrate_baseline:
                    self._on_recalibrate_baseline()
                logger.info("[SIMULATED] RB3: baseline recalibrated")
            else:
                await self._send_ack(command.command_id, Rb3CommandAckStatus.failed, "unknown_control_type")
                return

            await self._send_ack(command.command_id, Rb3CommandAckStatus.completed)
        except Exception as exc:
            logger.exception("RB3: command %s failed: %s", command.command_id, exc)
            await self._send_ack(command.command_id, Rb3CommandAckStatus.failed, str(exc))

    # ---- helpers ------------------------------------------------------------

    async def _send_ack(
        self,
        command_id: str,
        status: Rb3CommandAckStatus,
        detail: str | None = None,
    ) -> None:
        session_id = self._session_id_getter()
        session_token = self._session_token_getter()
        if not session_id or not session_token:
            logger.warning("RB3: cannot send ack — no active session")
            return
        ack = Rb3CommandAck(
            command_id=command_id,
            device_id=self._device_id,
            session_id=session_id,
            session_token=session_token,
            status=status,
            detail=detail,
        )
        try:
            self._ack_sender(ack)
        except Exception as exc:
            logger.warning("RB3: failed to send ack for %s: %s", command_id, exc)
