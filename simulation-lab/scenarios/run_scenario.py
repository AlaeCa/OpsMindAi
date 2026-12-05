#!/usr/bin/env python3
"""Reproducible fault-injection and reset runner for OpsMind AI Simulation Lab."""

import argparse
import json
import sys
import urllib.request
from pathlib import Path

SERVICE_URLS = {
    "api-gateway": "http://localhost:8080",
    "delivery-service": "http://localhost:8081",
    "chauffeur-service": "http://localhost:8082",
}


def post_json(url: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run or reset OpsMind AI lab scenarios")
    parser.add_argument("action", choices=["list", "inject", "reset"])
    parser.add_argument("--scenario", help="Scenario ID (e.g. SC01)")
    args = parser.parse_args()

    scenarios_file = Path(__file__).parent / "scenarios.json"
    scenarios = {s["id"]: s for s in json.loads(scenarios_file.read_text())}

    if args.action == "list":
        for sid, s in scenarios.items():
            print(f"{sid}: {s['name']} (target={s['target_service']})")
        return 0

    if args.action == "reset":
        for name, base_url in SERVICE_URLS.items():
            res = post_json(f"{base_url}/admin/fault", {"reset": True})
            print(f"Reset {name}: {res}")
        return 0

    if not args.scenario or args.scenario not in scenarios:
        print(f"Unknown scenario: {args.scenario}", file=sys.stderr)
        return 1

    sc = scenarios[args.scenario]
    base_url = SERVICE_URLS[sc["target_service"]]
    res = post_json(f"{base_url}/admin/fault", sc["fault_payload"])
    print(f"Injected {sc['id']} ({sc['name']}): {res}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
