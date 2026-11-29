"""Realtime hub: WebSocket connections, channel subscriptions, presence and delivery.

Access is checked when a client subscribes **and again for every message**, so a user
who leaves a group or loses the officer role stops receiving that channel at once
(ADR-04, docs/websocket.md). Writes never arrive over the socket; they go through REST.
"""

import contextlib
from collections.abc import Callable
from dataclasses import dataclass, field

import anyio
from fastapi import WebSocket
from sqlalchemy.orm import Session

from app import policy
from app.db import session_scope
from app.models import Draft, Post, User

# Optional extra rule per message, e.g. "may this user see this particular post?"
Audience = Callable[[Session, User], bool]


@dataclass(eq=False)
class Connection:
    """One open socket and the channels it listens to."""

    websocket: WebSocket
    user_id: int
    display_name: str
    channels: set[str] = field(default_factory=set)


def channel_allowed(db: Session, user: User, channel: str) -> bool | None:
    """Whether ``user`` may listen to ``channel``; ``None`` if the channel name is unknown."""
    kind, _, raw_id = channel.partition(":")
    if channel == "feed":
        return True
    if channel == "moderation":
        return policy.is_moderator(user)
    if kind in ("post", "draft") and raw_id.isdigit():
        if kind == "post":
            post = db.get(Post, int(raw_id))
            return post is not None and policy.can_view_post(db, user, post)
        draft = db.get(Draft, int(raw_id))
        return draft is not None and policy.can_edit_draft(db, user, draft)
    return None


class Hub:
    """In-process registry of connections (one backend process; see ADR-04)."""

    def __init__(self) -> None:
        self.connections: set[Connection] = set()

    def add(self, conn: Connection) -> None:
        """Register a freshly authenticated connection."""
        self.connections.add(conn)

    async def remove(self, conn: Connection) -> None:
        """Forget a connection and refresh presence in the drafts it was viewing."""
        self.connections.discard(conn)
        for channel in [c for c in conn.channels if c.startswith("draft:")]:
            await self.send_presence(channel)

    def viewers(self, channel: str) -> list[str]:
        """Display names currently subscribed to a channel, sorted, without duplicates."""
        return sorted({c.display_name for c in self.connections if channel in c.channels})

    async def send_presence(self, channel: str) -> None:
        """Tell everyone in a draft channel who else is there."""
        await self.broadcast(
            channel,
            {"type": "draft.presence", "draft_id": int(channel.split(":")[1]),
             "viewers": self.viewers(channel)},
        )  # fmt: skip

    async def broadcast(
        self, channel: str, message: dict, audience: Audience | None = None
    ) -> None:
        """Send ``message`` to each subscriber who is still allowed to receive it."""
        for conn in list(self.connections):
            if channel not in conn.channels:
                continue
            with session_scope() as db:
                user = db.get(User, conn.user_id)
                allowed = user is not None and channel_allowed(db, user, channel)
                if allowed and audience is not None:
                    allowed = audience(db, user)
                revoked = not (user is not None and channel_allowed(db, user, channel))
            if revoked:
                await self.revoke(conn, channel)
            elif allowed:
                await self._send(conn, {**message, "channel": channel})

    async def revoke(self, conn: Connection, channel: str) -> None:
        """Drop a channel the user may no longer listen to and say why."""
        conn.channels.discard(channel)
        await self._send(
            conn, {"type": "unsubscribed", "channel": channel, "reason": "access_revoked"}
        )
        if channel.startswith("draft:"):
            await self.send_presence(channel)

    async def recheck_user(self, user_id: int) -> None:
        """Re-evaluate every channel of a user right after their roles or groups change."""
        for conn in [c for c in self.connections if c.user_id == user_id]:
            with session_scope() as db:
                user = db.get(User, user_id)
                lost = [ch for ch in conn.channels if not channel_allowed(db, user, ch)]
            for channel in lost:
                await self.revoke(conn, channel)

    async def _send(self, conn: Connection, message: dict) -> None:
        try:
            await conn.websocket.send_json(message)
        except Exception:  # closed socket: forget it, the client will reconnect
            self.connections.discard(conn)


hub = Hub()


def _from_worker(func, *args) -> None:
    """Run an async hub call from a sync endpoint (FastAPI runs those in worker threads)."""
    # Outside a worker thread (scripts, direct calls) there is nobody to notify.
    with contextlib.suppress(RuntimeError):
        anyio.from_thread.run(func, *args)


def publish(channel: str, message: dict, audience: Audience | None = None) -> None:
    """Broadcast from REST endpoints after their database commit."""
    _from_worker(hub.broadcast, channel, message, audience)


def recheck_user(user_id: int) -> None:
    """Revoke channels a user lost after a membership or role change."""
    _from_worker(hub.recheck_user, user_id)
