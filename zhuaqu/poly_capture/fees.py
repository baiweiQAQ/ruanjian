from __future__ import annotations

from dataclasses import dataclass


DEFAULT_TAKER_FEE_RATE = 0.07


def validate_fee_rate(fee_rate: float) -> float:
    if fee_rate < 0:
        raise ValueError("fee_rate must be zero or positive.")
    return fee_rate


def taker_fee_per_share(price: float, fee_rate: float = DEFAULT_TAKER_FEE_RATE) -> float:
    """Polymarket taker fee per share: fee_rate * price * (1 - price)."""
    validate_fee_rate(fee_rate)
    if not 0.0 <= price <= 1.0:
        raise ValueError("price must be between 0 and 1.")
    return fee_rate * price * (1.0 - price)


def taker_fee_total(price: float, size: float, fee_rate: float = DEFAULT_TAKER_FEE_RATE) -> float:
    if size < 0:
        raise ValueError("size must be zero or positive.")
    return taker_fee_per_share(price, fee_rate) * size


def taker_buy_cost_per_share(price: float, fee_rate: float = DEFAULT_TAKER_FEE_RATE) -> float:
    return price + taker_fee_per_share(price, fee_rate)


def taker_sell_proceeds_per_share(price: float, fee_rate: float = DEFAULT_TAKER_FEE_RATE) -> float:
    return price - taker_fee_per_share(price, fee_rate)


@dataclass(frozen=True)
class TwoLegFeeMetrics:
    fee_rate: float
    yes_price: float
    no_price: float
    yes_taker_fee_per_share: float
    no_taker_fee_per_share: float
    taker_pair_cost_per_share: float
    taker_pair_edge_per_share: float
    maker_pair_cost_per_share: float
    maker_pair_edge_per_share: float


def two_leg_buy_metrics(
    yes_price: float,
    no_price: float,
    fee_rate: float = DEFAULT_TAKER_FEE_RATE,
) -> TwoLegFeeMetrics:
    yes_fee = taker_fee_per_share(yes_price, fee_rate)
    no_fee = taker_fee_per_share(no_price, fee_rate)
    taker_cost = yes_price + no_price + yes_fee + no_fee
    maker_cost = yes_price + no_price
    return TwoLegFeeMetrics(
        fee_rate=fee_rate,
        yes_price=yes_price,
        no_price=no_price,
        yes_taker_fee_per_share=yes_fee,
        no_taker_fee_per_share=no_fee,
        taker_pair_cost_per_share=taker_cost,
        taker_pair_edge_per_share=1.0 - taker_cost,
        maker_pair_cost_per_share=maker_cost,
        maker_pair_edge_per_share=1.0 - maker_cost,
    )


def remaining_basis_per_share(pair_cost_per_share: float, sold_leg_price: float, fee_rate: float) -> float:
    return pair_cost_per_share - taker_sell_proceeds_per_share(sold_leg_price, fee_rate)
