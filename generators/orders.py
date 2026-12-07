"""Simulador de ordenes de clientes de un broker ficticio de criptomonedas.

Cada evento es un dict serializable a JSON. El simulador conserva la posicion de
cada cliente para que la exposicion crezca y se reduzca de forma creible, e
introduce a proposito defectos de calidad que la etapa de transformacion debe
resolver: ordenes duplicadas, eventos tardios y canal nulo.
"""
from __future__ import annotations

import math
import random
import uuid
from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence
from datetime import datetime, timedelta, timezone

SYMBOL_WEIGHTS = {
    "BTCUSDT": 0.40,
    "ETHUSDT": 0.25,
    "SOLUSDT": 0.15,
    "XRPUSDT": 0.12,
    "BNBUSDT": 0.08,
}
# Mediana del monto por orden en USD y dispersion de la distribucion lognormal.
NOTIONAL_BY_SEGMENT = {
    "RETAIL": (250.0, 0.9),
    "PRO": (5_000.0, 0.8),
    "INSTITUTIONAL": (75_000.0, 0.7),
}
BUY_PROBABILITY = {"CONSERVADOR": 0.52, "MODERADO": 0.55, "AGRESIVO": 0.58}
CHANNELS = {"WEB": 0.35, "MOBILE": 0.50, "API": 0.15}
STATUSES = {"FILLED": 0.93, "REJECTED": 0.04, "CANCELLED": 0.03}

MEAN_SECONDS_BETWEEN_ORDERS = 1.0
DUPLICATE_RATE = 0.01
LATE_RATE = 0.02
NULL_CHANNEL_RATE = 0.005
# Sobre este uso del limite el cliente tiende a reducir su posicion.
REDUCE_THRESHOLD = 0.90
REDUCE_SELL_PROBABILITY = 0.80


def _pick(rng: random.Random, weights: Mapping[str, float]) -> str:
    return rng.choices(list(weights), weights=list(weights.values()), k=1)[0]


def _format_time(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )


class OrderSimulator:
    def __init__(
        self,
        clients: Sequence[Mapping[str, object]],
        reference_prices: Mapping[str, float],
        seed: int | None = None,
    ) -> None:
        self.clients = list(clients)
        self.prices = dict(reference_prices)
        self.rng = random.Random(seed)
        self.positions: dict[tuple[str, str], float] = defaultdict(float)

    def update_prices(self, reference_prices: Mapping[str, float]) -> None:
        self.prices.update(reference_prices)

    def _exposure(self, client_id: str) -> float:
        return sum(
            abs(quantity) * self.prices[symbol]
            for (owner, symbol), quantity in self.positions.items()
            if owner == client_id
        )

    def _choose_side(self, client: Mapping[str, object], symbol: str) -> str:
        client_id = str(client["client_id"])
        limit = float(client["exposure_limit_usd"])
        if self._exposure(client_id) >= REDUCE_THRESHOLD * limit:
            held = self.positions[(client_id, symbol)]
            reducing_side = "SELL" if held >= 0 else "BUY"
            other_side = "BUY" if reducing_side == "SELL" else "SELL"
            return (
                reducing_side
                if self.rng.random() < REDUCE_SELL_PROBABILITY
                else other_side
            )
        buy_probability = BUY_PROBABILITY[str(client["risk_profile"])]
        return "BUY" if self.rng.random() < buy_probability else "SELL"

    def _price(self, symbol: str, side: str, order_type: str) -> float:
        reference = self.prices[symbol]
        if order_type == "MARKET":
            return reference * (1 + self.rng.gauss(0, 0.0005))
        offset = self.rng.uniform(0, 0.005)
        return reference * (1 - offset if side == "BUY" else 1 + offset)

    def next_order(self, moment: datetime) -> dict[str, object]:
        client = self.rng.choice(self.clients)
        client_id = str(client["client_id"])
        symbol = _pick(self.rng, SYMBOL_WEIGHTS)
        side = self._choose_side(client, symbol)
        order_type = "MARKET" if self.rng.random() < 0.7 else "LIMIT"
        price = self._price(symbol, side, order_type)
        median, sigma = NOTIONAL_BY_SEGMENT[str(client["segment"])]
        notional = self.rng.lognormvariate(math.log(median), sigma)
        # se redondea antes de mover la posicion para que coincida con lo que se publica
        quantity = round(notional / price, 8)
        status = _pick(self.rng, STATUSES)
        if side == "SELL":
            # sin margen ni prestamos: no se puede vender mas de lo que se tiene
            held = math.floor(self.positions[(client_id, symbol)] * 1e8) / 1e8
            if held <= 0:
                status = "REJECTED"
            elif quantity > held:
                quantity = held
        if status == "FILLED":
            signed = quantity if side == "BUY" else -quantity
            self.positions[(client_id, symbol)] += signed

        event_time = moment
        if self.rng.random() < LATE_RATE:
            event_time = moment - timedelta(seconds=self.rng.uniform(60, 600))
        channel = (
            None if self.rng.random() < NULL_CHANNEL_RATE else _pick(self.rng, CHANNELS)
        )
        order_id = uuid.UUID(int=self.rng.getrandbits(128), version=4)
        return {
            "order_id": str(order_id),
            "event_time": _format_time(event_time),
            "client_id": client_id,
            "symbol": symbol,
            "side": side,
            "order_type": order_type,
            "quantity": quantity,
            "price": round(price, 4),
            "channel": channel,
            "status": status,
        }

    def stream(self, start: datetime) -> Iterator[dict[str, object]]:
        """Produce ordenes indefinidamente usando un reloj simulado."""
        moment = start
        while True:
            moment += timedelta(
                seconds=self.rng.expovariate(1 / MEAN_SECONDS_BETWEEN_ORDERS)
            )
            order = self.next_order(moment)
            yield order
            if self.rng.random() < DUPLICATE_RATE:
                yield dict(order)
