# Voice Agent Runtime

A browser-based voice-agent starter using a Pipecat cascade pipeline (speech-to-text → language model → text-to-speech).

This directory contains the current runnable voice runtime and React client. Workflow behavior is currently demonstrated by a collections example and is not yet fully configurable.

## Stack

- **Orchestration:** Pipecat
- **Transport:** SmallWebRTC
- **Speech-to-text:** Deepgram
- **Language model:** OpenAI
- **Text-to-speech:** Cartesia
- **Client:** React + Vite

## Setup

### Server

```bash
cd server
uv sync
cp .env.example .env
# Add your provider API keys to .env
uv run bot.py
```

### Client

In a second terminal:

```bash
cd client
npm install
cp env.example .env.local
npm run dev
```

Open the local URL printed by Vite.

## Behavioral evaluations

The starter text and audio evaluation scenarios live in `server/evals/`. They exercise the base voice interaction path. Add workflow-specific scenarios and critical policy assertions before relying on an agent for a real task.

From the server directory, with the bot running in another terminal:

```bash
uv run pipecat eval run evals/starter_text.yaml -v
uv run pipecat eval run evals/starter_audio.yaml -v
```

## Project structure

```text
pipecat-quickstart/
├── server/       # Python voice pipeline
└── client/       # React browser client
```

See the repository root README for scope, limitations, data handling, and roadmap.
