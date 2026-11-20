"""Genera el catalogo sintetico de clientes del broker ficticio (clients.csv)."""
from __future__ import annotations

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

FIELDS = [
    "client_id",
    "segment",
    "country",
    "risk_profile",
    "exposure_limit_usd",
    "signup_date",
]

# Peso del segmento en la cartera y rango de su limite de exposicion en USD.
SEGMENTS = {
    "RETAIL": {"weight": 0.80, "limit": (2_000, 25_000)},
    "PRO": {"weight": 0.17, "limit": (25_000, 250_000)},
    "INSTITUTIONAL": {"weight": 0.03, "limit": (250_000, 2_000_000)},
}
COUNTRIES = {"MX": 0.45, "CO": 0.20, "AR": 0.15, "CL": 0.12, "PE": 0.08}
RISK_PROFILES = {"CONSERVADOR": 0.35, "MODERADO": 0.45, "AGRESIVO": 0.20}
FIRST_SIGNUP = date(2022, 1, 1)
LAST_SIGNUP = date(2026, 10, 31)


def _pick(rng: random.Random, weights: dict[str, float]) -> str:
    return rng.choices(list(weights), weights=list(weights.values()), k=1)[0]


def generate_clients(count: int = 500, seed: int = 42) -> list[dict[str, str | int]]:
    rng = random.Random(seed)
    segment_weights = {name: cfg["weight"] for name, cfg in SEGMENTS.items()}
    signup_days = (LAST_SIGNUP - FIRST_SIGNUP).days
    clients = []
    for number in range(1, count + 1):
        segment = _pick(rng, segment_weights)
        low, high = SEGMENTS[segment]["limit"]
        clients.append(
            {
                "client_id": f"C{number:04d}",
                "segment": segment,
                "country": _pick(rng, COUNTRIES),
                "risk_profile": _pick(rng, RISK_PROFILES),
                "exposure_limit_usd": int(round(rng.uniform(low, high), -2)),
                "signup_date": (
                    FIRST_SIGNUP + timedelta(days=rng.randint(0, signup_days))
                ).isoformat(),
            }
        )
    return clients


def write_clients(path: Path, clients: list[dict[str, str | int]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(clients)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/clients.csv"))
    parser.add_argument("--count", type=int, default=500)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    write_clients(args.output, generate_clients(args.count, args.seed))
