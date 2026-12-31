"""Collections platform domain services.

This package is intentionally separate from the Pipecat voice runtime. Runtime
integration happens only after the persistence contract and migrations are
configured for the deployment environment.
"""

from .ledger import (
    IdempotencyConflictError,
    InteractionEvent,
    InteractionLedger,
    LedgerRecord,
)

__all__ = [
    "IdempotencyConflictError",
    "InteractionEvent",
    "InteractionLedger",
    "LedgerRecord",
]
