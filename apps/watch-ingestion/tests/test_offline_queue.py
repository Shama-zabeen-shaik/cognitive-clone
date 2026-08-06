"""Tests for the offline event queue."""

from __future__ import annotations

import pytest
from offline_queue import EventStatus, OfflineQueue


class TestEnqueue:
    def test_enqueue_returns_true(self):
        q = OfflineQueue(max_size=10)
        assert q.enqueue("evt-1", {"type": "watch_feature"}) is True

    def test_enqueue_idempotent(self):
        q = OfflineQueue(max_size=10)
        q.enqueue("evt-1", {"type": "watch_feature"})
        q.enqueue("evt-1", {"type": "watch_feature"})  # duplicate
        assert q.total_count == 1
        assert q.duplicate_count == 1

    def test_enqueue_evicts_oldest_when_full(self):
        q = OfflineQueue(max_size=3)
        q.enqueue("evt-1", {})
        q.enqueue("evt-2", {})
        q.enqueue("evt-3", {})
        q.enqueue("evt-4", {})  # should evict evt-1
        assert q.total_count == 3
        assert q.dropped_count == 1
        # evt-1 should be gone
        batch = q.next_batch(limit=10)
        ids = [e.event_id for e in batch]
        assert "evt-1" not in ids
        assert "evt-4" in ids


class TestBatchRetrieval:
    def test_next_batch_returns_pending_only(self):
        q = OfflineQueue(max_size=100)
        q.enqueue("evt-1", {})
        q.enqueue("evt-2", {})
        q.enqueue("evt-3", {})
        q.mark_sent("evt-1")
        batch = q.next_batch(limit=10)
        ids = [e.event_id for e in batch]
        assert "evt-1" not in ids
        assert "evt-2" in ids
        assert "evt-3" in ids

    def test_next_batch_respects_limit(self):
        q = OfflineQueue(max_size=100)
        for i in range(10):
            q.enqueue(f"evt-{i}", {})
        batch = q.next_batch(limit=3)
        assert len(batch) == 3

    def test_empty_batch_when_all_sent(self):
        q = OfflineQueue(max_size=100)
        q.enqueue("evt-1", {})
        q.mark_sent("evt-1")
        batch = q.next_batch(limit=10)
        assert len(batch) == 0


class TestStatusTransitions:
    def test_mark_sent(self):
        q = OfflineQueue(max_size=10)
        q.enqueue("evt-1", {})
        q.mark_sent("evt-1")
        entry = q._index["evt-1"]
        assert entry.status == EventStatus.SENT
        assert entry.sent_at is not None

    def test_mark_acked(self):
        q = OfflineQueue(max_size=10)
        q.enqueue("evt-1", {})
        q.mark_sent("evt-1")
        q.mark_acked("evt-1")
        entry = q._index["evt-1"]
        assert entry.status == EventStatus.ACKED
        assert entry.acked_at is not None

    def test_late_mark_sent_cannot_move_acked_event_backwards(self):
        q = OfflineQueue(max_size=10)
        q.enqueue("evt-1", {})
        q.mark_acked("evt-1")
        q.mark_sent("evt-1")
        assert q._index["evt-1"].status == EventStatus.ACKED

    def test_requeue_unacked_sent_for_reconnect_replay(self):
        q = OfflineQueue(max_size=10)
        q.enqueue("evt-1", {})
        q.enqueue("evt-2", {})
        q.mark_sent("evt-1")
        q.mark_acked("evt-2")

        assert q.requeue_unacked_sent() == 1
        assert q._index["evt-1"].status == EventStatus.PENDING
        assert q._index["evt-2"].status == EventStatus.ACKED

    def test_mark_failed_increments_retry(self):
        q = OfflineQueue(max_size=10)
        q.enqueue("evt-1", {})
        q.mark_sent("evt-1")
        q.mark_failed("evt-1")
        entry = q._index["evt-1"]
        assert entry.retry_count == 1
        assert entry.status == EventStatus.PENDING  # re-queued

    def test_dead_letter_after_max_retries(self):
        q = OfflineQueue(max_size=10)
        q.enqueue("evt-1", {})
        for _ in range(8):  # MAX_RETRY_COUNT = 8
            q.mark_sent("evt-1")
            q.mark_failed("evt-1")
        entry = q._index["evt-1"]
        assert entry.status == EventStatus.DEAD_LETTERED
        assert q.dead_letter_count == 1


class TestActiveCount:
    def test_active_count_includes_pending_and_sent(self):
        q = OfflineQueue(max_size=100)
        q.enqueue("evt-1", {})
        q.enqueue("evt-2", {})
        q.enqueue("evt-3", {})
        q.mark_sent("evt-1")
        q.mark_acked("evt-2")
        assert q.active_count == 2  # evt-1 (SENT) + evt-3 (PENDING)

    def test_active_count_zero_when_all_acked(self):
        q = OfflineQueue(max_size=100)
        q.enqueue("evt-1", {})
        q.mark_sent("evt-1")
        q.mark_acked("evt-1")
        assert q.active_count == 0


class TestDiagnostics:
    def test_diagnostics_structure(self):
        q = OfflineQueue(max_size=100)
        q.enqueue("evt-1", {})
        diag = q.diagnostics()
        assert "active" in diag
        assert "total" in diag
        assert "dropped" in diag
        assert "duplicates" in diag
        assert "acked" in diag
        assert "dead_lettered" in diag


class TestClear:
    def test_clear_empties_queue(self):
        q = OfflineQueue(max_size=100)
        for i in range(5):
            q.enqueue(f"evt-{i}", {})
        q.clear()
        assert q.total_count == 0
        assert q.active_count == 0
