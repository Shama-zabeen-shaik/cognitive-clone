"""Coordinate a user-consented support moment across local devices."""

from __future__ import annotations

from datetime import UTC, datetime

from app.schemas.dashboard import (
    SupportActionRequest,
    SupportActionResponse,
    SupportTargetResult,
)
from app.schemas.device_protocol import CommandDispatchRequest, CommandType
from app.schemas.watch_protocol import WatchCommandDispatchRequest, WatchInterventionType
from app.services.arduino_channel import get_arduino_channel
from app.services.device_channel import PhoneNotConnectedError, get_phone_channel
from app.services.live_state import get_live_state_service
from app.services.watch_channel import WatchNotConnectedError, get_watch_channel

async def orchestrate_support(request: SupportActionRequest) -> SupportActionResponse:
    started_at = datetime.now(UTC)
    results: list[SupportTargetResult] = []

    if request.mode == "clear":
        phone_type = CommandType.cancel_intervention
        watch_type = WatchInterventionType.cancel
        arduino_command = ("outputs_clear", 0)
        get_live_state_service().clear_manual_support()
    elif request.mode == "calm":
        phone_type = CommandType.show_nudge
        watch_type = WatchInterventionType.quiet_check_in
        arduino_command = ("pixels_state", "calm")
        get_live_state_service().start_manual_support(request.duration_seconds, started_at)
    else:
        phone_type = CommandType.start_breathing
        watch_type = WatchInterventionType.guided_breathing
        arduino_command = ("pixels_state", "breathing")
        get_live_state_service().start_manual_support(request.duration_seconds, started_at)

    try:
        command = await get_phone_channel().dispatch_command(
            CommandDispatchRequest(
                command_type=phone_type,
                payload={
                    "durationSeconds": request.duration_seconds,
                    "audioAllowed": request.audio_allowed,
                    "source": "cognitive_clone_orchestrator",
                },
            )
        )
        results.append(
            SupportTargetResult(
                target="phone",
                status="dispatched",
                detail="Consent-aware guidance dispatched.",
                command_id=command.command_id,
            )
        )
    except PhoneNotConnectedError:
        results.append(SupportTargetResult(target="phone", status="unavailable", detail="Phone is not live."))
    except Exception as exc:  # noqa: BLE001
        results.append(SupportTargetResult(target="phone", status="failed", detail=str(exc)))

    try:
        command = await get_watch_channel().dispatch_command(
            WatchCommandDispatchRequest(
                intervention_type=watch_type,
                duration_seconds=request.duration_seconds,
                intensity=0.45,
                reason_code="user_consented_multiverse_support",
            )
        )
        results.append(
            SupportTargetResult(
                target="watch",
                status="dispatched",
                detail="Glanceable haptic guidance dispatched.",
                command_id=command.command_id,
            )
        )
    except WatchNotConnectedError:
        results.append(SupportTargetResult(target="watch", status="unavailable", detail="Watch is not live."))
    except Exception as exc:  # noqa: BLE001
        results.append(SupportTargetResult(target="watch", status="failed", detail=str(exc)))

    try:
        command = get_arduino_channel().enqueue(*arduino_command)
        results.append(
            SupportTargetResult(
                target="arduino",
                status="dispatched",
                detail="Ambient workspace response queued for device polling.",
                command_id=command["command_id"],
            )
        )
    except Exception as exc:  # noqa: BLE001
        results.append(SupportTargetResult(target="arduino", status="failed", detail=str(exc)))

    return SupportActionResponse(
        mode=request.mode,
        started_at=started_at,
        results=results,
    )
