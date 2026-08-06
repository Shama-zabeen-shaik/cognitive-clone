"""Watch command handler — processes intervention commands from the backend.

Implements the full command lifecycle:
- ACCEPTED → STARTED → COMPLETED / CANCELLED / FAILED / TIMED_OUT / SNOOZED
- Expiry-aware (stale commands are rejected)
- Cancellable at any time
- Deduplicated by commandId
- Concurrent-conflict protection (one active intervention at a time)
- Auditable (all transitions logged)
- Safe after reconnect (stale commands ignored)

The backend selects the intervention. The watch renders it.
No diagnosis, no medical claims.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Callable, Optional

try:
    from .haptic_renderer import HapticSimulator, build_timeline_for_intervention
    from .models import (
        WatchCommandAck,
        WatchCommandAckStatus,
        WatchInterventionCommand,
        WatchInterventionType,
    )
except ImportError:
    from haptic_renderer import HapticSimulator, build_timeline_for_intervention  # type: ignore[no-redef]
    from models import (  # type: ignore[no-redef]
        WatchCommandAck,
        WatchCommandAckStatus,
        WatchInterventionCommand,
        WatchInterventionType,
    )

logger = logging.getLogger(__name__)


class CommandHandler:
    """Processes watch intervention commands from the backend.

    One active intervention at a time. Commands that arrive while an
    intervention is active are rejected (unless they are CANCEL commands).
    """

    def __init__(
        self,
        device_id: str,
        session_id_getter: Callable[[], str | None],
        session_token_getter: Callable[[], str | None],
        ack_sender: Callable[[WatchCommandAck], None],
        haptic_renderer: HapticSimulator | None = None,
    ) -> None:
        self._device_id = device_id
        self._session_id_getter = session_id_getter
        self._session_token_getter = session_token_getter
        self._ack_sender = ack_sender
        self._haptic = haptic_renderer or HapticSimulator()

        self._active_command_id: str | None = None
        self._seen_command_ids: set[str] = set()
        self._active_task: asyncio.Task | None = None
        self._snooze_until: datetime | None = None
        self._cooldown_until: datetime | None = None

    # ---- public API ---------------------------------------------------------

    def handle_command(self, command: WatchInterventionCommand) -> None:
        """Dispatch a command from the backend. Non-blocking."""
        asyncio.create_task(self._handle_async(command))

    async def _handle_async(self, command: WatchInterventionCommand) -> None:
        now = datetime.now(timezone.utc)

        # CANCEL command — always accepted
        if command.intervention_type == WatchInterventionType.cancel:
            await self._cancel_active(command.command_id)
            return

        # Deduplication
        if command.command_id in self._seen_command_ids:
            logger.info("Watch: duplicate command %s ignored", command.command_id)
            return
        self._seen_command_ids.add(command.command_id)

        # Expiry check
        if command.expires_at and now > command.expires_at:
            logger.info(
                "Watch: stale command %s (expired %s) ignored",
                command.command_id,
                command.expires_at.isoformat(),
            )
            await self._send_ack(command.command_id, WatchCommandAckStatus.timed_out, "command_expired")
            return

        # Snooze check
        if self._snooze_until and now < self._snooze_until:
            logger.info("Watch: command %s suppressed (snoozed until %s)", command.command_id, self._snooze_until)
            await self._send_ack(command.command_id, WatchCommandAckStatus.snoozed, "user_snoozed")
            return

        # Concurrent conflict
        if self._active_command_id is not None:
            logger.info(
                "Watch: command %s rejected — intervention %s already active",
                command.command_id,
                self._active_command_id,
            )
            await self._send_ack(command.command_id, WatchCommandAckStatus.failed, "intervention_already_active")
            return

        # Accept and start
        await self._send_ack(command.command_id, WatchCommandAckStatus.accepted)
        self._active_command_id = command.command_id
        self._active_task = asyncio.create_task(
            self._run_intervention(command)
        )

    async def _run_intervention(self, command: WatchInterventionCommand) -> None:
        """Run the intervention and report status transitions."""
        try:
            await self._send_ack(command.command_id, WatchCommandAckStatus.started)

            timeline = build_timeline_for_intervention(
                command.intervention_type,
                intensity=command.intensity,
                breathing_pattern=command.breathing_pattern,
            )

            completed = await self._haptic.render(timeline)

            if completed:
                await self._send_ack(command.command_id, WatchCommandAckStatus.completed)
            else:
                await self._send_ack(command.command_id, WatchCommandAckStatus.cancelled, "user_cancelled")

        except asyncio.CancelledError:
            await self._send_ack(command.command_id, WatchCommandAckStatus.cancelled, "task_cancelled")
        except Exception as exc:
            logger.exception("Watch: intervention %s failed: %s", command.command_id, exc)
            await self._send_ack(command.command_id, WatchCommandAckStatus.failed, str(exc))
        finally:
            if self._active_command_id == command.command_id:
                self._active_command_id = None
                self._active_task = None

    async def _cancel_active(self, cancel_command_id: str) -> None:
        """Cancel the currently active intervention."""
        if self._active_command_id is None:
            logger.info("Watch: cancel command %s — no active intervention", cancel_command_id)
            return
        logger.info("Watch: cancelling active intervention %s", self._active_command_id)
        self._haptic.cancel()
        if self._active_task and not self._active_task.done():
            self._active_task.cancel()

    def snooze(self, duration_seconds: float = 300.0) -> None:
        """Snooze proactive interventions for the given duration."""
        self._snooze_until = datetime.now(timezone.utc).replace(
            second=0, microsecond=0
        )
        import datetime as dt
        self._snooze_until = datetime.now(timezone.utc) + dt.timedelta(seconds=duration_seconds)
        logger.info("Watch: interventions snoozed for %.0fs", duration_seconds)

    def unsnooze(self) -> None:
        self._snooze_until = None

    def submit_feedback(
        self,
        command_id: str,
        feedback: str,
    ) -> None:
        """Submit user feedback (helpful / not_helpful / false_alarm)."""
        asyncio.create_task(
            self._send_ack(command_id, WatchCommandAckStatus.completed, user_feedback=feedback)
        )
        logger.info("Watch: user feedback for %s: %s", command_id, feedback)

    @property
    def is_intervention_active(self) -> bool:
        return self._active_command_id is not None

    @property
    def active_command_id(self) -> str | None:
        return self._active_command_id

    # ---- helpers ------------------------------------------------------------

    async def _send_ack(
        self,
        command_id: str,
        status: WatchCommandAckStatus,
        detail: str | None = None,
        user_feedback: str | None = None,
    ) -> None:
        session_id = self._session_id_getter()
        session_token = self._session_token_getter()
        if not session_id or not session_token:
            logger.warning("Watch: cannot send ack — no active session")
            return
        ack = WatchCommandAck(
            command_id=command_id,
            device_id=self._device_id,
            session_id=session_id,
            session_token=session_token,
            status=status,
            detail=detail,
            user_feedback=user_feedback,
        )
        try:
            self._ack_sender(ack)
        except Exception as exc:
            logger.warning("Watch: failed to send ack for %s: %s", command_id, exc)
