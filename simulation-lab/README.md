# OpsMind AI — Simulation Laboratory

Isolated Docker-based microservices lab (`api-gateway` -> `delivery-service` -> `chauffeur-service` -> `postgres-lab` / `redis-lab`) for reproducible incident generation.

## Scenarios (`SC01`–`SC12`)

See [scenarios.json](scenarios.json) for all 12 documented failure scenarios, expected root causes, expected evidence, and permitted remediations.

## Usage

```bash
# Start simulation + observability stacks
docker compose --profile observability --profile simulation up -d --build

# List scenarios
python3 simulation-lab/scenarios/run_scenario.py list

# Inject scenario SC01 (PostgreSQL unavailable)
python3 simulation-lab/scenarios/run_scenario.py inject --scenario SC01

# Reset all lab services
python3 simulation-lab/scenarios/run_scenario.py reset
```

> **Safety:** Never run fault injection against production infrastructure.
