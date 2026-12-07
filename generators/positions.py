"""Genera las posiciones iniciales de cada cliente (positions_seed.csv).

Cada cliente arranca usando entre 30 % y 70 % de su limite, repartido entre las
criptomonedas con los mismos pesos del simulador de ordenes.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

from generators.orders import SYMBOL_WEIGHTS

FIELDS = ["client_id", "symbol", "quantity", "as_of"]
AS_OF = "2026-12-01T00:00:00Z"


def generate_positions(clients, prices, seed=42):
    rng = random.Random(seed)
    positions = []
    for client in clients:
        budget = float(client["exposure_limit_usd"]) * rng.uniform(0.30, 0.70)
        # cada cliente tiene entre 1 y 5 criptomonedas
        how_many = rng.randint(1, len(SYMBOL_WEIGHTS))
        symbols = rng.sample(list(SYMBOL_WEIGHTS), k=how_many)
        total_weight = sum(SYMBOL_WEIGHTS[s] for s in symbols)
        for symbol in symbols:
            usd = budget * SYMBOL_WEIGHTS[symbol] / total_weight
            positions.append(
                {
                    "client_id": client["client_id"],
                    "symbol": symbol,
                    "quantity": round(usd / prices[symbol], 8),
                    "as_of": AS_OF,
                }
            )
    return positions


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clients", type=Path, default=Path("data/clients.csv"))
    parser.add_argument("--prices", type=Path, default=Path("samples/collection_report.json"))
    parser.add_argument("--output", type=Path, default=Path("data/positions_seed.csv"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    with args.clients.open(encoding="utf-8") as handle:
        clients = list(csv.DictReader(handle))
    prices = json.loads(args.prices.read_text(encoding="utf-8"))["reference_prices"]
    rows = generate_positions(clients, prices, args.seed)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} posiciones en {args.output}")
