from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.websocket_hub import hub

router = APIRouter(tags=["live"])


@router.websocket("/api/v1/live")
async def live_ws(websocket: WebSocket) -> None:
    await hub.connect(websocket)
    try:
        while True:
            # This hub is broadcast-only from the server's perspective; it
            # still awaits client frames so disconnects are detected promptly.
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await hub.disconnect(websocket)
