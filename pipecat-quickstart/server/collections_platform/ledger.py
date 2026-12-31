"""Append-only, tenant-scoped borrower interaction ledger.

The repository accepts an asyncpg-compatible pool by duck typing. Keeping the
driver out of this module makes the domain contract easy to test and prevents
the voice runtime from acquiring a database dependency before it is wired in.
"""

from __future__ import annotations

import json
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping, Protocol, Sequence
from uuid import UUID


CHANNELS = frozenset({"voice", "sms", "email", "whatsapp", "agent_console", "system"})
DIRECTIONS = frozenset({"inbound", "outbound", "internal"})
ACTOR_TYPES = frozenset({"borrower", "ai_agent", "human_agent", "system"})
MAX_PAYLOAD_BYTES = 64 * 1024


class IdempotencyConflictError(ValueError):
    """Raised when one idempotency key is reused for a different event."""


class AsyncConnection(Protocol):
    """Small subset of the asyncpg connection contract used by this module."""

    def transaction(self) -> AbstractAsyncContextManager[Any]: ...

    async def execute(self, query: str, *args: Any) -> str: ...

    async def fetchrow(self, query: str, *args: Any) -> Mapping[str, Any] | None: ...

    async def fetch(self, query: str, *args: Any) -> Sequence[Mapping[str, Any]]: ...


class AsyncPool(Protocol):
    """Small subset of the asyncpg pool contract used by this module."""

    def acquire(self) -> AbstractAsyncContextManager[AsyncConnection]: ...


@dataclass(frozen=True, slots=True)
class InteractionEvent:
    """An immutable event emitted by a call, agent, workflow, or lender system.

    borrower_ref and loan_ref are stable references from the tenant's lender
    system. They are not phone numbers, email addresses, or other direct PII.
    Keep payloads small and avoid storing full transcripts, credentials, card
    data, authentication secrets, or government identifiers here.
    """

    tenant_id: UUID
    borrower_ref: str
    event_type: str
    channel: str
    direction: str
    actor_type: str
    loan_ref: str | None = None
    call_id: str | None = None
    actor_ref: str | None = None
    outcome: str | None = None
    payload: Mapping[str, Any] = field(default_factory=dict)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    idempotency_key: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.tenant_id, UUID):
            raise TypeError("tenant_id must be a UUID")

        self._validate_required_text("borrower_ref", self.borrower_ref, 200)
        self._validate_required_text("event_type", self.event_type, 100)

        if self.channel not in CHANNELS:
            raise ValueError(f"channel must be one of: {', '.join(sorted(CHANNELS))}")
        if self.direction not in DIRECTIONS:
            raise ValueError(f"direction must be one of: {', '.join(sorted(DIRECTIONS))}")
        if self.actor_type not in ACTOR_TYPES:
            raise ValueError(f"actor_type must be one of: {', '.join(sorted(ACTOR_TYPES))}")

        for name, value, maximum in (
            ("loan_ref", self.loan_ref, 200),
            ("call_id", self.call_id, 200),
            ("actor_ref", self.actor_ref, 200),
            ("outcome", self.outcome, 100),
            ("idempotency_key", self.idempotency_key, 200),
        ):
            if value is not None:
                self._validate_required_text(name, value, maximum)

        if self.occurred_at.tzinfo is None or self.occurred_at.utcoffset() is None:
            raise ValueError("occurred_at must be timezone-aware")

        if not isinstance(self.payload, Mapping):
            raise TypeError("payload must be a mapping")

        try:
            encoded_payload = json.dumps(
                dict(self.payload),
                ensure_ascii=False,
                separators=(",", ":"),
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("payload must contain JSON-serializable values") from exc

        if len(encoded_payload.encode("utf-8")) > MAX_PAYLOAD_BYTES:
            raise ValueError(f"payload must not exceed {MAX_PAYLOAD_BYTES} bytes")

    @staticmethod
    def _validate_required_text(name: str, value: str, maximum: int) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")
        if value != value.strip():
            raise ValueError(f"{name} must not have leading or trailing whitespace")
        if len(value) > maximum:
            raise ValueError(f"{name} must not exceed {maximum} characters")


@dataclass(frozen=True, slots=True)
class LedgerRecord:
    """Persisted form of an interaction event."""

    id: UUID
    tenant_id: UUID
    borrower_ref: str
    event_type: str
    channel: str
    direction: str
    actor_type: str
    loan_ref: str | None
    call_id: str | None
    actor_ref: str | None
    outcome: str | None
    payload: Mapping[str, Any]
    occurred_at: datetime
    recorded_at: datetime
    idempotency_key: str | None


_INSERT_EVENT_SQL = """
INSERT INTO collections_interaction_events (
    tenant_id, borrower_ref, loan_ref, call_id, event_type, channel,
    direction, actor_type, actor_ref, outcome, payload, occurred_at,
    idempotency_key
)
VALUES (
    $1::uuid, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::jsonb, $12, $13
)
ON CONFLICT (tenant_id, idempotency_key) DO NOTHING
RETURNING
    id, tenant_id, borrower_ref, event_type, channel, direction, actor_type,
    loan_ref, call_id, actor_ref, outcome, payload, occurred_at, recorded_at,
    idempotency_key
"""

_SELECT_BY_IDEMPOTENCY_SQL = """
SELECT
    id, tenant_id, borrower_ref, event_type, channel, direction, actor_type,
    loan_ref, call_id, actor_ref, outcome, payload, occurred_at, recorded_at,
    idempotency_key
FROM collections_interaction_events
WHERE tenant_id = $1::uuid AND idempotency_key = $2
"""

_BORROWER_TIMELINE_SQL = """
SELECT
    id, tenant_id, borrower_ref, event_type, channel, direction, actor_type,
    loan_ref, call_id, actor_ref, outcome, payload, occurred_at, recorded_at,
    idempotency_key
FROM collections_interaction_events
WHERE tenant_id = $1::uuid AND borrower_ref = $2
ORDER BY occurred_at DESC, recorded_at DESC
LIMIT $3
"""


class InteractionLedger:
    """Append and query a borrower's shared interaction history.

    pool should be an asyncpg.Pool (or an object implementing the same small
    acquire/transaction/fetch API). Every operation sets a transaction-local
    tenant context; the SQL migration enforces that context with PostgreSQL RLS.
    """

    def __init__(self, pool: AsyncPool) -> None:
        self._pool = pool

    async def append(self, event: InteractionEvent) -> LedgerRecord:
        """Append an event, returning the existing record for safe retries."""
        payload_json = json.dumps(
            dict(event.payload),
            ensure_ascii=False,
            separators=(",", ":"),
        )

        async with self._pool.acquire() as connection:
            async with connection.transaction():
                await self._set_tenant(connection, event.tenant_id)
                row = await connection.fetchrow(
                    _INSERT_EVENT_SQL,
                    str(event.tenant_id),
                    event.borrower_ref,
                    event.loan_ref,
                    event.call_id,
                    event.event_type,
                    event.channel,
                    event.direction,
                    event.actor_type,
                    event.actor_ref,
                    event.outcome,
                    payload_json,
                    event.occurred_at,
                    event.idempotency_key,
                )

                if row is None:
                    if event.idempotency_key is None:
                        raise RuntimeError(
                            "event insert returned no record without an idempotency key"
                        )
                    row = await connection.fetchrow(
                        _SELECT_BY_IDEMPOTENCY_SQL,
                        str(event.tenant_id),
                        event.idempotency_key,
                    )
                    if row is None:
                        raise RuntimeError(
                            "idempotent event could not be read after insert conflict"
                        )

                    existing = self._record_from_row(row)
                    if not self._matches(existing, event):
                        raise IdempotencyConflictError(
                            "idempotency_key is already associated with a different event"
                        )
                    return existing

                return self._record_from_row(row)

    async def for_borrower(
        self,
        tenant_id: UUID,
        borrower_ref: str,
        *,
        limit: int = 50,
    ) -> list[LedgerRecord]:
        """Return the newest events for one borrower within one tenant."""
        if not isinstance(tenant_id, UUID):
            raise TypeError("tenant_id must be a UUID")
        InteractionEvent._validate_required_text("borrower_ref", borrower_ref, 200)
        if not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200")

        async with self._pool.acquire() as connection:
            async with connection.transaction():
                await self._set_tenant(connection, tenant_id)
                rows = await connection.fetch(
                    _BORROWER_TIMELINE_SQL,
                    str(tenant_id),
                    borrower_ref,
                    limit,
                )

        return [self._record_from_row(row) for row in rows]

    @staticmethod
    async def _set_tenant(connection: AsyncConnection, tenant_id: UUID) -> None:
        await connection.execute(
            "SELECT set_config('app.tenant_id', $1, true)",
            str(tenant_id),
        )

    @staticmethod
    def _record_from_row(row: Mapping[str, Any]) -> LedgerRecord:
        payload = row["payload"]
        if isinstance(payload, str):
            payload = json.loads(payload)
        elif isinstance(payload, bytes):
            payload = json.loads(payload.decode("utf-8"))

        return LedgerRecord(
            id=UUID(str(row["id"])),
            tenant_id=UUID(str(row["tenant_id"])),
            borrower_ref=str(row["borrower_ref"]),
            event_type=str(row["event_type"]),
            channel=str(row["channel"]),
            direction=str(row["direction"]),
            actor_type=str(row["actor_type"]),
            loan_ref=row["loan_ref"],
            call_id=row["call_id"],
            actor_ref=row["actor_ref"],
            outcome=row["outcome"],
            payload=dict(payload),
            occurred_at=row["occurred_at"],
            recorded_at=row["recorded_at"],
            idempotency_key=row["idempotency_key"],
        )

    @staticmethod
    def _matches(record: LedgerRecord, event: InteractionEvent) -> bool:
        return (
            record.tenant_id == event.tenant_id
            and record.borrower_ref == event.borrower_ref
            and record.event_type == event.event_type
            and record.channel == event.channel
            and record.direction == event.direction
            and record.actor_type == event.actor_type
            and record.loan_ref == event.loan_ref
            and record.call_id == event.call_id
            and record.actor_ref == event.actor_ref
            and record.outcome == event.outcome
            and dict(record.payload) == dict(event.payload)
            and record.occurred_at == event.occurred_at
            and record.idempotency_key == event.idempotency_key
        )
