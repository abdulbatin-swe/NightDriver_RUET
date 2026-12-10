"""Per-session sequence ordering, out-of-order buffering, and gap-timeout handling."""

import asyncio
import time
from typing import Any, Awaitable, Callable

from app.core.idempotency import check_processed_idempotency, store_processed_response
from app.models.events import ValidatedEvent
from app.models.session import PendingEvent, SessionState
from app.utils.logging import logger

ExecuteFn = Callable[[SessionState, ValidatedEvent], tuple[int, dict[str, Any]]]


class EventOrderingCoordinator:
    """Coordinates strict seq-order execution and gap timeouts for a single session."""

    def __init__(self, execute_fn: ExecuteFn) -> None:
        self._execute_fn = execute_fn

    def _run_one_locked(
        self, session: SessionState, event: ValidatedEvent
    ) -> tuple[int, dict[str, Any]]:
        status_code, body = self._execute_fn(session, event)
        store_processed_response(session, event, status_code, body)
        session.next_seq += 1
        return status_code, body

    def _drain_ready_locked(self, session: SessionState) -> None:
        while session.next_seq in session.pending:
            pending_entry = session.pending.pop(session.next_seq)
            status_code, body = self._run_one_locked(session, pending_entry.event)
            if not pending_entry.future.done():
                pending_entry.future.set_result((status_code, body))

    def _refresh_gap_timer_locked(self, session: SessionState) -> None:
        if not session.pending:
            session.gap_deadline = None
            if session.gap_timer_task is not None and not session.gap_timer_task.done():
                session.gap_timer_task.cancel()
            session.gap_timer_task = None
            return

        earliest_seq = min(session.pending.keys())
        earliest_entry = session.pending[earliest_seq]
        new_deadline = earliest_entry.arrived_at + (session.gap_timeout_ms / 1000.0)
        session.gap_deadline = new_deadline

        if (
            session.gap_timer_task is None
            or session.gap_timer_task.done()
            or session.gap_timer_task.cancelling() > 0
        ):
            session.gap_timer_task = asyncio.create_task(
                self._gap_timer_loop(session)
            )

    async def _gap_timer_loop(self, session: SessionState) -> None:
        try:
            while True:
                async with session.lock:
                    if not session.pending or session.gap_deadline is None:
                        session.gap_timer_task = None
                        session.gap_deadline = None
                        return
                    remaining = session.gap_deadline - time.monotonic()
                    if remaining <= 0:
                        min_seq = min(session.pending.keys())
                        if min_seq > session.next_seq:
                            for skipped in range(session.next_seq, min_seq):
                                session.given_up_seqs.add(skipped)
                            logger.debug(
                                "Session %s giving up on gap seq %s..%s",
                                session.session_id,
                                session.next_seq,
                                min_seq - 1,
                            )
                            session.next_seq = min_seq
                        self._drain_ready_locked(session)
                        if not session.pending:
                            session.gap_deadline = None
                            session.gap_timer_task = None
                            return
                        earliest_seq = min(session.pending.keys())
                        session.gap_deadline = (
                            session.pending[earliest_seq].arrived_at
                            + (session.gap_timeout_ms / 1000.0)
                        )
                        continue

                await asyncio.sleep(remaining)
        except asyncio.CancelledError:
            return

    async def submit(
        self, session: SessionState, event: ValidatedEvent
    ) -> tuple[int, dict[str, Any]]:
        """Submit a validated event for ordered execution within session."""
        wait_future: asyncio.Future[tuple[int, dict[str, Any]]] | None = None

        async with session.lock:
            # 1. Already processed -> idempotency / mismatch
            dup = check_processed_idempotency(session, event)
            if dup is not None:
                return dup

            # 2. Past a skipped gap -> STALE_SEQ
            if event.seq < session.next_seq:
                return 409, {"error": "STALE_SEQ"}

            # 3. Currently buffered out-of-order -> duplicate or payload mismatch
            existing_pending = session.pending.get(event.seq)
            if existing_pending is not None:
                if existing_pending.event.canonical_payload != event.canonical_payload:
                    return 409, {"error": "PAYLOAD_MISMATCH"}
                wait_future = existing_pending.future
            elif event.seq == session.next_seq:
                # 4. In-order arrival: process immediately and drain contiguous pending
                status_code, body = self._run_one_locked(session, event)
                self._drain_ready_locked(session)
                self._refresh_gap_timer_locked(session)
                return status_code, body
            else:
                # 5. Out-of-order future event: buffer and ensure gap timer is running
                loop = asyncio.get_running_loop()
                wait_future = loop.create_future()
                session.pending[event.seq] = PendingEvent(
                    seq=event.seq,
                    event=event,
                    arrived_at=time.monotonic(),
                    future=wait_future,
                )
                self._refresh_gap_timer_locked(session)

        assert wait_future is not None
        return await wait_future
