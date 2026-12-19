# Open Voice Agent

An extensible, policy-aware AI voice agent starter built with [Pipecat](https://github.com/pipecat-ai/pipecat).

Open Voice Agent provides a foundation for building conversational voice applications with configurable workflows, explicit policy controls, structured outcomes, integrations, and evaluation.

> **Project status: Early-stage prototype.** This repository is a development starter, not a production-ready calling platform. It has not been security, privacy, reliability, scale, or compliance certified. Use synthetic data and test environments only.

## What it provides

- Real-time browser voice interaction.
- A modular speech-to-text, language-model, and text-to-speech pipeline.
- A browser client for starting and inspecting voice sessions.
- A starting point for workflow-specific prompts and deterministic policy checks.
- Structured event capture and optional follow-up notifications.
- Pipecat behavioral evaluation scaffolding.

## Architecture

```text
Browser / Voice transport
          |
          v
    Pipecat runtime
          |
    Speech-to-text
          |
 Conversation model
          |
  Workflow + policy layer
          |
 Structured outcomes / tools
          |
 Integrations and event sinks
          |
    Text-to-speech
          |
    User / caller
```

The language model handles natural conversation. Application code should own policy decisions, permissions, validation, state transitions, and external side effects. A model response alone must never be treated as proof that an action succeeded.

## Example workflows

Workflow-specific behavior belongs in configuration and dedicated workflow modules, not in the generic runtime.

- **Collections:** payment intent, promise-to-pay capture, already-paid reports, disputes, hardship handling, and human follow-up.
- **Customer support:** issue triage, information capture, and escalation.
- **Personal assistant:** call screening, message capture, and routing.
- **Appointments:** availability checks and scheduling through an authorised integration.
- **Lead qualification:** needs discovery and structured lead capture.

The collections scenario is an illustrative workflow, not a statement that the framework is approved for regulated financial services.

## Technology

| Layer | Current implementation |
|---|---|
| Voice orchestration | Pipecat |
| Browser transport | SmallWebRTC |
| Speech-to-text | Deepgram |
| Conversation model | OpenAI |
| Text-to-speech | Cartesia |
| Browser client | React + Vite |
| Policy / workflow logic | Python |
| Demo event persistence | Local JSONL |
| Optional notifications | SMTP adapter |

Provider integrations are replaceable design choices, not requirements of the product architecture.

## Repository layout

```text
.
├── pipecat-quickstart/
│   ├── server/       # Workflow-neutral Pipecat runtime
│   │   ├── adapters/ # Local event-store and notification examples
│   │   └── examples/collections/ # Collections-specific policy example
│   └── client/       # Browser-based React client
└── README.md
```

## Run locally

### Prerequisites

- Python 3.11–3.14
- [uv](https://docs.astral.sh/uv/)
- Node.js and npm
- API credentials for the configured speech and model providers

### Start the server

```bash
cd pipecat-quickstart/server
cp .env.example .env
# Add provider credentials to .env
uv sync
uv run bot.py
```

### Start the browser client

In a second terminal:

```bash
cd pipecat-quickstart/client
npm install
npm run dev
```

Open the local URL printed by Vite.

Never commit API keys, local environment files, recordings, transcripts, or real personal data.

## Configuration and workflow boundaries

The current runtime still contains a collections demonstration workflow. It is being separated from the generic runtime. Do not treat the current server as a neutral, plug-and-play agent until a workflow configuration interface is implemented.

A production deployment should provide, at minimum:

- Explicit workflow configuration and versioning.
- A deterministic policy and permission boundary around tools and side effects.
- Call/session-scoped state and durable event persistence.
- Authenticated integration adapters with retries and idempotency.
- Human handoff with confirmed delivery semantics.
- Data minimisation, retention, access controls, and audit trails.
- Operational observability for latency, failures, interruptions, and policy outcomes.
- Repeatable functional, safety, regression, load, and security testing.

## Known limitations

- No live telephony provider integration or outbound phone calling is configured.
- No production CRM, ticketing, calendar, or agent desktop integration is configured.
- Local JSONL and email are demonstration adapters, not durable workflow infrastructure.
- Workflow policy is currently embedded in the collections example and must be separated before general-purpose use.
- Callback date/time extraction and repeat-session lifecycle behavior have known reliability gaps.
- No production security, privacy, compliance, load, or reliability testing has been completed.

## Evaluation

The repository includes Pipecat's starter text and audio evaluation scenarios. They validate the scaffold's basic interaction path; they are not evidence of workflow correctness or production performance. Add scenario-specific evaluations for every workflow and measure critical policy failures separately from conversational quality.

## Roadmap

1. Extract a workflow-neutral runtime and move collections behavior into a named example.
2. Introduce versioned workflow configuration, policy interfaces, and outcome schemas.
3. Add pluggable event stores and integration adapters.
4. Add call/session lifecycle isolation, idempotency, retries, and verified handoff.
5. Build an observability and evaluation surface.
6. Add optional telephony transports and deployment profiles.

## Contributing

Contributions should keep provider-specific code behind adapters, keep workflow policy out of the generic runtime, and include tests for new policy or state behavior.

## License

License terms are not yet defined. Do not assume this repository is licensed for reuse until a LICENSE file is added.
