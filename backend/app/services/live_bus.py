import asyncio
from typing import Dict, Set
from fastapi import WebSocket


class LiveEventBus:
    def __init__(self):
        self._connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, hackathon_id: str, websocket: WebSocket):
        await websocket.accept()
        if hackathon_id not in self._connections:
            self._connections[hackathon_id] = set()
        self._connections[hackathon_id].add(websocket)

    def disconnect(self, hackathon_id: str, websocket: WebSocket):
        if hackathon_id in self._connections:
            self._connections[hackathon_id].discard(websocket)
            if not self._connections[hackathon_id]:
                del self._connections[hackathon_id]

    async def broadcast(self, hackathon_id: str, event_type: str, data: dict):
        if hackathon_id not in self._connections:
            return
        dead = []
        message = {"event": event_type, "hackathon_id": hackathon_id, "data": data}
        for ws in list(self._connections[hackathon_id]):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(hackathon_id, ws)

    def sync_broadcast(self, hackathon_id: str, event_type: str, data: dict):
        """Helper to fire broadcast tasks from synchronous FastAPI router endpoints."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.broadcast(hackathon_id, event_type, data))
        except RuntimeError:
            pass


live_bus = LiveEventBus()
