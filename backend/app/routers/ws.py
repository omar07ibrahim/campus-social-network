"""WebSocket endpoint ``/ws``: authentication, subscribe/unsubscribe, ping.

Protocol and every message type are documented in docs/websocket.md.
"""

import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.auth import user_from_token
from app.db import session_scope
from app.models import User
from app.realtime import Connection, channel_allowed, hub

router = APIRouter()

CLOSE_INVALID_TOKEN = 4401


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str | None = None) -> None:
    """Live updates. Browsers cannot set headers on a WebSocket, so the bearer token
    travels as the ``token`` query parameter."""
    await websocket.accept()
    with session_scope() as db:
        user = user_from_token(db, token)
        identity = (user.id, user.display_name, user.role) if user else None
    if identity is None:
        await websocket.send_json(
            {"type": "error", "code": "invalid_token", "detail": "Sign in again"}
        )
        await websocket.close(code=CLOSE_INVALID_TOKEN)
        return

    conn = Connection(websocket, user_id=identity[0], display_name=identity[1])
    hub.add(conn)
    await websocket.send_json(
        {
            "type": "ready",
            "user": {"id": identity[0], "display_name": identity[1], "role": identity[2]},
        }
    )
    try:
        while True:
            raw = await websocket.receive_text()
            await _handle(conn, raw)
    except WebSocketDisconnect:
        pass
    finally:
        await hub.remove(conn)


async def _handle(conn: Connection, raw: str) -> None:
    """Process one client message."""
    try:
        message = json.loads(raw)
        kind = message["type"]
    except (ValueError, KeyError, TypeError):
        await conn.websocket.send_json(
            {"type": "error", "code": "bad_message", "detail": "Expected JSON with a type"}
        )
        return

    if kind == "ping":
        await conn.websocket.send_json({"type": "pong"})
    elif kind == "subscribe":
        await _subscribe(conn, str(message.get("channel", "")))
    elif kind == "unsubscribe":
        channel = str(message.get("channel", ""))
        conn.channels.discard(channel)
        await conn.websocket.send_json(
            {"type": "unsubscribed", "channel": channel, "reason": "client"}
        )
        if channel.startswith("draft:"):
            await hub.send_presence(channel)
    else:
        await conn.websocket.send_json(
            {"type": "error", "code": "unknown_type", "detail": f"Unknown message type {kind!r}"}
        )


async def _subscribe(conn: Connection, channel: str) -> None:
    with session_scope() as db:
        allowed = channel_allowed(db, db.get(User, conn.user_id), channel)
    if allowed is None:
        await conn.websocket.send_json(
            {"type": "error", "code": "unknown_channel", "channel": channel,
             "detail": "No such channel"}
        )  # fmt: skip
        return
    if not allowed:
        # The connection stays open; only this channel is refused.
        await conn.websocket.send_json(
            {"type": "error", "code": "forbidden_channel", "channel": channel,
             "detail": "You are not allowed to join this channel"}
        )  # fmt: skip
        return
    conn.channels.add(channel)
    await conn.websocket.send_json({"type": "subscribed", "channel": channel})
    if channel.startswith("draft:"):
        await hub.send_presence(channel)
