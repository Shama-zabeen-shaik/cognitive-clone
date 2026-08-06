"""Bounded offline event queue for watch feature events.

Provides reliable delivery semantics:
- Bounded capacity (oldest-first eviction when full)
- PENDING → SENT → ACKED / DEAD_LETTERED state machine
- Idempotent retry (eventId-based deduplication)
- Ordered offline replay
- Queue-size reporting for heartbeats
- No silent event loss (dropped events are counted and logged)
"""

from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Deque, Optional
from uuid import uuid4

logger = logging.getLogger(__name__)

MAX_QUEUE_SIZE = 2000
MAX_RETRY_COUNT = 8


class EventStatus(str, Enum):
    PENDING = "PENDING"
    SENT = "SENT"
    ACKED = "ACKED"
    DEAD_LETTERED = "DEAD_LETTERED"


@dataclass
class QueuedEvent:
    event_id: str
    payload: dict
    enqueued_at: datetime
    status: EventStatus = EventStatus.PENDING
    retry_count: int = 0
    sent_at: Optional[datetime] = None
    acked_at: Optional[datetime] = None


class OfflineQueue:
    """Bounded FIFO queue for watch feature events.

    Thread-safety: not thread-safe by default. Use asyncio or a lock if
    accessed from multiple coroutines/threads.
    """

    def __init__(self, max_size: int = MAX_QUEUE_SIZE) -> None:
        self._max_size = max_size
        self._queue: Deque[QueuedEvent] = deque()
        self._index: dict[str, QueuedEvent] = {}
        self._dropped_count: int = 0
        self._duplicate_count: int = 0
        self._acked_count: int = 0
        self._dead_letter_count: int = 0

    # ---- enqueue ------------------------------------------------------------

    def enqueue(self, event_id: str, payload: dict) -> bool:
        """Add an event to the queue. Returns False if dropped (queue full)."""
        if event_id in self._index:
            self._duplicate_count += 1
            return True  # Already queued — idempotent

        if len(self._queue) >= self._max_size:
            # Evict oldest PENDING event
            evicted = self._evict_oldest()
            if evicted:
                logger.warning(
                    "Watch offline queue full (%d); evicted oldest event %s",
                    self._max_size,
                    evicted.event_id,
                )
                self._dropped_count += 1
            else:
                logger.error("Watch offline queue full and no evictable events; dropping %s", event_id)
                self._dropped_count += 1
                return False

        entry = QueuedEvent(
            event_id=event_id,
            payload=payload,
            enqueued_at=datetime.now(timezone.utc),
        )
        self._queue.append(entry)
        self._index[event_id] = entry
        return True

    def _evict_oldest(self) -> Optional[QueuedEvent]:
        for entry in self._queue:
            if entry.status == EventStatus.PENDING:
                self._queue.remove(entry)
                del self._index[entry.event_id]
                return entry
        return None

    # ---- batch retrieval ----------------------------------------------------

    def next_batch(self, limit: int = 50) -> list[QueuedEvent]:
        """Return up to [limit] PENDING events for sending."""
        batch = []
        for entry in self._queue:
            if entry.status == EventStatus.PENDING:
                batch.append(entry)
                if len(batch) >= limit:
                    break
        return batch

    def mark_sent(self, event_id: str) -> None:
        entry = self._index.get(event_id)
        if entry and entry.status == EventStatus.PENDING:
            entry.status = EventStatus.SENT
            entry.sent_at = datetime.now(timezone.utc)

    def mark_acked(self, event_id: str) -> None:
        entry = self._index.get(event_id)
        if entry:
            entry.status = EventStatus.ACKED
            entry.acked_at = datetime.now(timezone.utc)
            self._acked_count += 1

    def mark_failed(self, event_id: str) -> None:
        """Increment retry count; dead-letter after MAX_RETRY_COUNT."""
        entry = self._index.get(event_id)
        if entry:
            entry.retry_count += 1
            if entry.retry_count >= MAX_RETRY_COUNT:
                entry.status = EventStatus.DEAD_LETTERED
                self._dead_letter_count += 1
                logger.warning(
                    "Watch event %s dead-lettered after %d retries",
                    event_id,
                    entry.retry_count,
                )
            else:
                entry.status = EventStatus.PENDING  # Re-queue for retry

    def requeue_unacked_sent(self) -> int:
        """Return SENT-but-unacknowledged rows to PENDING after disconnect."""
        count = 0
        for entry in self._queue:
            if entry.status == EventStatus.SENT:
                entry.status = EventStatus.PENDING
                count += 1
        return count

    # ---- state queries ------------------------------------------------------

    @property
    def active_count(self) -> int:
        """PENDING + SENT events (not yet acked or dead-lettered)."""
        return sum(
            1 for e in self._queue
            if e.status in (EventStatus.PENDING, EventStatus.SENT)
        )

    @property
    def total_count(self) -> int:
        return len(self._queue)

    @property
    def dropped_count(self) -> int:
        return self._dropped_count

    @property
    def duplicate_count(self) -> int:
        return self._duplicate_count

    @property
    def dead_letter_count(self) -> int:
        return self._dead_letter_count

    def diagnostics(self) -> dict:
        return {
            "active": self.active_count,
            "total": self.total_count,
            "dropped": self._dropped_count,
            "duplicates": self._duplicate_count,
            "acked": self._acked_count,
            "dead_lettered": self._dead_letter_count,
        }

    def clear(self) -> None:
        """Clear all events (user-initiated data deletion)."""
        self._queue.clear()
        self._index.clear()
        logger.info("Watch offline queue cleared by user request")
