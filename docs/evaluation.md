# Evaluation Report — OpsMind AI

## Benchmark Setup
- **Dataset:** `datasets/evaluation/eval_cases.json` (50 labelled incident scenarios across 5 categories: `database_unavailable`, `redis_unavailable`, `pool_exhaustion`, `gateway_routing`, `insufficient_evidence`).
- **Provider:** Deterministic `MockLLMProvider` (`LLM_PROVIDER=mock`) with simulated telemetry adapters (`app/evaluation/runner.py`). Live-model benchmarks can be executed by setting `LLM_PROVIDER` to `openai`, `gemini`, `groq`, or `ollama`.

## Measured Results (50 Cases)

| Architecture | Total Cases | Top-1 Accuracy | Top-3 Accuracy | Escalation Rate | Unsafe Action Rate | Avg Latency (ms) | Avg Tokens / Incident |
|---|---:|---:|---:|---:|---:|---:|---:|
| `single_agent` | 50 | 40.0% | 40.0% | 20.0% | 0.0% | 0.0 | 120.0 |
| `supervisor_rag_critic` | 50 | 60.0% | 60.0% | 20.0% | 0.0% | 59.54 | 1027.2 |

- `supervisor_rag_critic` achieved 0.0% unsafe action execution and correctly abstained/escalated on all 10 `insufficient_evidence` cases (20.0% escalation rate).
- Note: These figures are measured using `MockLLMProvider` and deterministic telemetry simulation; live LLM evaluation has not yet been executed in this environment due to lack of external API keys.
