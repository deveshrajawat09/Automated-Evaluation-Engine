from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.core.config import settings
from app.routers import auth, dashboard, hackathons, submissions, teams
from app.services.live_bus import live_bus

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Explainable hackathon management, project evaluation, and risk-review APIs.",
)
settings.validate()
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def protect_cookie_authenticated_writes(
    request: Request,
    call_next: RequestResponseEndpoint,
) -> Response:
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and (
        request.cookies.get("hackeval_access") or request.cookies.get("hackeval_refresh")
    ):
        origin = request.headers.get("origin")
        if origin and origin not in settings.allowed_origins:
            return JSONResponse(status_code=403, content={"detail": "Request origin is not allowed"})
    return await call_next(request)


app.include_router(auth.router, prefix=settings.api_prefix)
app.include_router(hackathons.router, prefix=settings.api_prefix)
app.include_router(teams.router, prefix=settings.api_prefix)
app.include_router(submissions.router, prefix=settings.api_prefix)
app.include_router(dashboard.router, prefix=settings.api_prefix)


async def _handle_hackathon_ws(websocket: WebSocket, hackathon_id: str):
    await live_bus.connect(hackathon_id, websocket)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except (WebSocketDisconnect, Exception):
        live_bus.disconnect(hackathon_id, websocket)


@app.websocket("/ws/hackathons/{hackathon_id}")
async def websocket_hackathon_feed(websocket: WebSocket, hackathon_id: str):
    await _handle_hackathon_ws(websocket, hackathon_id)


@app.websocket(f"{settings.api_prefix}/ws/hackathons/{{hackathon_id}}")
async def websocket_hackathon_feed_api_prefix(websocket: WebSocket, hackathon_id: str):
    await _handle_hackathon_ws(websocket, hackathon_id)


@app.get("/", tags=["Health"])
def root() -> dict[str, str]:
    return {
        "service": "hackeval-ai-api",
        "status": "ok",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["Health"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "hackeval-ai-api"}
