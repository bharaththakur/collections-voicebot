"""Unit tests for the collections interaction ledger (no database required)."""

import json
import unittest
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from collections_platform.ledger import (
    IdempotencyConflictError,
    InteractionEvent,
    InteractionLedger,
)


class FakeConnection:
    """Tiny asyncpg-like fake for repository contract tests."""

    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.tenant_context: UUID | None = None
        self.tenant_context_history: list[UUID] = []

    @asynccontextmanager
    async def transaction(self):
        yield

    async def execute(self, query: str, *args):
        if "set_config('app.tenant_id'" in query:
            self.tenant_context = UUID(args[0])
            self.tenant_context_history.append(self.tenant_context)
        return "SELECT 1"

    async def fetchrow(self, query: str, *args):
        if query.lstrip().startswith("INSERT INTO collections_interaction_events"):
            (
                tenant_id,
                borrower_ref,
                loan_ref,
                call_id,
                event_type,
                channel,
                direction,
                actor_type,
                actor_ref,
                outcome,
                payload_json,
                occurred_at,
                idempotency_key,
            ) = args

            if idempotency_key is not None and any(
                row["tenant_id"] == UUID(tenant_id)
                and row["idempotency_key"] == idempotency_key
                for row in self.rows
            ):
                return None

            row = {
                "id": uuid4(),
                "tenant_id": UUID(tenant_id),
                "borrower_ref": borrower_ref,
                "loan_ref": loan_ref,
                "call_id": call_id,
                "event_type": event_type,
                "channel": channel,
                "direction": direction,
                "actor_type": actor_type,
                "actor_ref": actor_ref,
                "outcome": outcome,
                "payload": json.loads(payload_json),
                "occurred_at": occurred_at,
                "recorded_at": datetime.now(UTC),
                "idempotency_key": idempotency_key,
            }
            self.rows.append(row)
            return row

        if "FROM collections_interaction_events" in query:
            tenant_id, idempotency_key = args
            return next(
                (
                    row for row in self.rows
                    if row["tenant_id"] == UUID(tenant_id)
                    and row["idempotency_key"] == idempotency_key
                ),
                None,
            )

        raise AssertionError(f"Unexpected fetchrow query: {query}")

    async def fetch(self, query: str, *args):
        tenant_id, borrower_ref, limit = args
        visible_rows = [
            row for row in self.rows
            if row["tenant_id"] == UUID(tenant_id)
            and row["borrower_ref"] == borrower_ref
            and row["tenant_id"] == self.tenant_context
        ]
        visible_rows.sort(
            key=lambda row: (row["occurred_at"], row["recorded_at"]),
            reverse=True,
        )
        return visible_rows[:limit]


class FakePool:
    def __init__(self) -> None:
        self.connection = FakeConnection()

    def acquire(self):
        @asynccontextmanager
        async def acquired():
            yield self.connection

        return acquired()


class InteractionLedgerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.pool = FakePool()
        self.ledger = InteractionLedger(self.pool)
        self.tenant_id = uuid4()

    def make_event(
        self,
        *,
        event_type: str = "contact.not_answered",
        occurred_at: datetime | None = None,
        idempotency_key: str | None = None,
        payload: dict | None = None,
        call_id: str = "call-001",
    ) -> InteractionEvent:
        return InteractionEvent(
            tenant_id=self.tenant_id,
            borrower_ref="lender-borrower-1042",
            loan_ref="loan-2048",
            call_id=call_id,
            event_type=event_type,
            channel="voice",
            direction="outbound",
            actor_type="ai_agent",
            outcome="not_answered",
            payload=payload if payload is not None else {"attempt": 1},
            occurred_at=occurred_at or datetime.now(timezone.utc),
            idempotency_key=idempotency_key,
        )

    async def test_events_from_multiple_calls_share_one_borrower_timeline(self) -> None:
        first_time = datetime.now(timezone.utc) - timedelta(hours=1)
        second_time = first_time + timedelta(minutes=30)

        await self.ledger.append(
            self.make_event(
                event_type="contact.not_answered",
                occurred_at=first_time,
                idempotency_key="event-1",
            )
        )
        await self.ledger.append(
            self.make_event(
                event_type="call.completed",
                occurred_at=second_time,
                call_id="call-002",
                idempotency_key="event-2",
                payload={"summary": "Borrower requested a callback"},
            )
        )

        timeline = await self.ledger.for_borrower(
            self.tenant_id,
            "lender-borrower-1042",
        )

        self.assertEqual([event.event_type for event in timeline], [
            "call.completed",
            "contact.not_answered",
        ])
        self.assertEqual(timeline[0].call_id, "call-002")
        self.assertEqual(timeline[1].call_id, "call-001")

    async def test_retry_with_same_idempotency_key_returns_original_record(self) -> None:
        event = self.make_event(idempotency_key="provider-event-123")

        first = await self.ledger.append(event)
        retry_event = self.make_event(idempotency_key="provider-event-123")
        retry = await self.ledger.append(retry_event)

        self.assertEqual(first.id, retry.id)
        self.assertEqual(len(self.pool.connection.rows), 1)

    async def test_reusing_idempotency_key_for_different_event_is_rejected(self) -> None:
        first = self.make_event(
            idempotency_key="provider-event-123",
            payload={"attempt": 1},
        )
        conflicting = self.make_event(
            idempotency_key="provider-event-123",
            payload={"attempt": 2},
        )
        await self.ledger.append(first)

        with self.assertRaises(IdempotencyConflictError):
            await self.ledger.append(conflicting)

    async def test_timeline_is_tenant_scoped(self) -> None:
        await self.ledger.append(self.make_event(idempotency_key="tenant-a-event"))

        other_tenant_timeline = await self.ledger.for_borrower(
            uuid4(),
            "lender-borrower-1042",
        )

        self.assertEqual(other_tenant_timeline, [])
        self.assertTrue(self.pool.connection.tenant_context_history)

    async def test_invalid_event_data_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            InteractionEvent(
                tenant_id=self.tenant_id,
                borrower_ref="lender-borrower-1042",
                event_type="contact.not_answered",
                channel="fax",
                direction="outbound",
                actor_type="ai_agent",
            )

        with self.assertRaises(ValueError):
            self.make_event(occurred_at=datetime.now())

        with self.assertRaises(ValueError):
            self.make_event(payload={"large": "x" * 70_000})

    async def test_timeline_limit_is_bounded(self) -> None:
        with self.assertRaises(ValueError):
            await self.ledger.for_borrower(
                self.tenant_id,
                "lender-borrower-1042",
                limit=500,
            )


if __name__ == "__main__":
    unittest.main()
