import asyncio
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.clock import utc_now
from app.data.ticker import Tick, tick_store

router = APIRouter(tags=["ws"])


class ConnectionManager:
    """Manages active /ws/live WebSocket clients and broadcasts typed envelopes."""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)

    async def broadcast(self, msg_type: str, data: dict[str, Any]) -> None:
        envelope = {
            "type": msg_type,
            "ts": utc_now().isoformat(),
            "data": data,
        }
        dead: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(envelope)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


ws_manager = ConnectionManager()


async def _on_tick(tick: Tick) -> None:
    await ws_manager.broadcast("tick", tick.to_payload())


tick_store.subscribe_listener(_on_tick)


@router.websocket("/ws/live")
async def websocket_live(websocket: WebSocket) -> None:
    """Stream live ticks, system state, and alerts to the frontend."""
    await ws_manager.connect(websocket)
    try:
        # Send latest snapshot of ticks immediately on connect
        for tick in tick_store.all_ticks():
            await websocket.send_json(
                {
                    "type": "tick",
                    "ts": utc_now().isoformat(),
                    "data": tick.to_payload(),
                }
            )
        while True:
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=25.0)
            except TimeoutError:
                await websocket.send_json(
                    {"type": "heartbeat", "ts": utc_now().isoformat(), "data": {}}
                )
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
