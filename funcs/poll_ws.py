import asyncio
import json
import time

import websockets
from loguru import logger

from funcs.polls_api_models import BotEventFrame

DEBOUNCE_SECONDS = 1.0
TAG_DEBOUNCE_SECONDS = 5.0
RECONNECT_BACKOFF_INITIAL = 1.0
RECONNECT_BACKOFF_MAX = 60.0
DEBOUNCE_CHECK_INTERVAL = 0.25


def ws_url_from_base(base_url: str) -> str:
    base = base_url.rstrip("/")
    if base.startswith("https://"):
        return base.replace("https://", "wss://", 1) + "/bot/events"
    return base.replace("http://", "ws://", 1) + "/bot/events"


class PollWebSocketClient:
    def __init__(self, api_client, on_poll_update, on_full_resync, on_tag_update=None):
        """on_poll_update(poll_id) — called after the debounce window expires for a poll.
        on_full_resync() — called after every successful (re)connect.
        on_tag_update(tag_id) — called after the tag debounce window (5 s) expires
        for a tag create/update. Optional; tags frames are dropped when absent."""
        self.api_client = api_client
        self.on_poll_update = on_poll_update
        self.on_full_resync = on_full_resync
        self.on_tag_update = on_tag_update
        self._running = False
        self._dirty: dict[int, float] = {}
        self._dirty_tags: dict[int, float] = {}
        self._debounce_task = None

    async def start(self, ws_url: str, token: str):
        self._running = True
        self._debounce_task = asyncio.create_task(self._debounce_loop())

        backoff = RECONNECT_BACKOFF_INITIAL
        while self._running:
            try:
                async with websockets.connect(
                    ws_url,
                    additional_headers={"Authorization": f"Bearer {token}"},
                ) as ws:
                    hello = json.loads(await ws.recv())
                    if hello.get("type") != "connected":
                        raise ConnectionError("Unexpected handshake")
                    await self.on_full_resync()
                    backoff = RECONNECT_BACKOFF_INITIAL
                    async for message in ws:
                        try:
                            frame = BotEventFrame.model_validate_json(message)
                        except Exception as e:
                            logger.warning("discarding malformed frame: {}", e)
                            continue
                        if frame.table == "tags":
                            if self.on_tag_update is not None:
                                logger.debug(
                                    "frame received: {} {} tag {}",
                                    frame.table,
                                    frame.operation,
                                    frame.id,
                                )
                                self._dirty_tags[frame.id] = time.monotonic()
                            continue
                        if frame.table not in ("polls", "votes"):
                            continue
                        logger.debug(
                            "frame received: {} {} poll {}",
                            frame.table,
                            frame.operation,
                            frame.id,
                        )
                        self._dirty[frame.id] = time.monotonic()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                if not self._running:
                    break
                logger.info("ws disconnected: {}; reconnect in {}s", e, backoff)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, RECONNECT_BACKOFF_MAX)

    async def stop(self):
        self._running = False
        if self._debounce_task:
            self._debounce_task.cancel()

    async def _debounce_loop(self):
        while True:
            await asyncio.sleep(DEBOUNCE_CHECK_INTERVAL)
            now = time.monotonic()
            expired = [pid for pid, ts in self._dirty.items() if now - ts >= DEBOUNCE_SECONDS]
            for poll_id in expired:
                del self._dirty[poll_id]
                logger.debug("debounce expired for poll {}", poll_id)
                try:
                    await self.on_poll_update(poll_id)
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    logger.error("ws handler error for poll {}: {}", poll_id, e)
            expired_tags = [
                tid
                for tid, ts in self._dirty_tags.items()
                if now - ts >= TAG_DEBOUNCE_SECONDS
            ]
            for tag_id in expired_tags:
                del self._dirty_tags[tag_id]
                logger.debug("debounce expired for tag {}", tag_id)
                if self.on_tag_update is None:
                    continue
                try:
                    await self.on_tag_update(tag_id)
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    logger.error("ws handler error for tag {}: {}", tag_id, e)
