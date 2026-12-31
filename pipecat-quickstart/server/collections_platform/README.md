# Collections Platform — interaction ledger foundation

This package is the first platform slice alongside the existing Pipecat voice
runtime. It establishes one append-only history for events produced by voice
agents, human agents, workflows, and other channels.

## What is included

- A typed event contract with tenant, borrower, loan, call, actor, channel,
  direction, outcome, event time, metadata, and idempotency key.
- An async repository that appends events and reads a borrower's timeline.
- A PostgreSQL migration with borrower-timeline indexes and row-level security.
- Unit tests using a small asyncpg-compatible fake; tests do not need a database.

The ledger can represent outcomes such as contact.not_answered,
borrower.wrong_person, conversation.flagged_abusive, call.completed,
payment.claimed, and payment.reconciled. Event names are application-level
contracts and should be versioned deliberately.

## What is not wired yet

This first commit does not change bot.py, the Pipecat pipeline, the React
console, or the current JSONL event adapter. It does not create a live
PostgreSQL connection, run migrations automatically, or send emails or human
handoff notifications.

Before using it in a deployment:

1. Provision PostgreSQL and apply
   migrations/0001_interaction_ledger.sql using a controlled migration process.
2. Create an application database role that is not a superuser and does not
   have BYPASSRLS.
3. Add and pin an async PostgreSQL driver in the server dependency lock.
4. Create the pool at application startup and inject it into InteractionLedger.
5. Emit events from the call/workflow layer only after the related operation
   has actually occurred.

Tenant identity is an authentication boundary. The tenant_id passed to this
repository must be resolved from authenticated server-side context; never take
it from borrower input, an arbitrary request field, or an LLM response. Grant
the application database role only the SELECT and INSERT privileges it needs
on this event table. Keep migration/admin credentials separate from runtime
credentials.

Each repository operation sets app.tenant_id transaction-locally. PostgreSQL
row-level security then constrains reads and writes to that tenant. Do not
connect with a superuser or a role that bypasses row-level security.

## Data handling rules

- borrower_ref and loan_ref are stable identifiers from the lender system,
  not phone numbers, email addresses, or names.
- The event payload is limited to 64 KiB and should contain structured metadata,
  not full call transcripts or audio.
- Never store card security codes, passwords, PINs, OTPs, or government IDs in
  the event payload.
- An idempotency key is scoped to a tenant. Replaying the same event returns
  the original record; attempting to reuse the key for different event content
  raises IdempotencyConflictError.

## Run the tests

From pipecat-quickstart/server:

    python -m unittest collections_platform.test_ledger -v

## Next platform slice

Add a commitment ledger for promises-to-pay and callbacks. Commitments need
their own structured records and lifecycle events so an AI agent, human agent,
and future channel all see the same active promise. A claimed payment must
remain distinct from a lender-verified payment. The interaction timeline will
link to those records; it must not become the mutable source of truth for them.
