# ADR-002: Provider-Independent LLM & Deterministic Test Mode

- **Status:** Accepted
- **Date:** 2026-12-05

## Context
Routine CI, unit, workflow, and security tests must run deterministically without paid LLM API keys or network access, while production/staging deployments must support Gemini, OpenAI, Groq, and local Ollama models.

## Decision
Implement `app/providers/llm_factory.py` exposing a unified `BaseLLMProvider` interface returning structured Pydantic outputs, with a deterministic `mock` provider alongside `openai`, `gemini`, `groq`, and `ollama` adapters.

## Consequences
- All unit, workflow, policy, and API tests run offline and reproducibly.
- Live-model evaluations can be executed against any configured provider without changing agent code.
