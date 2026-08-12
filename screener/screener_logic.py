"""共享筛选逻辑：两套策略共用的形态条件与排除规则纯函数。

约定：单只股票的行情以 dict / pd.Series 形式传入，需包含以下字段：
symbol, name, price, pre_close, open, high, low, close, pct_change,
volume_ratio, turnover_rate, total_mv
其中 close 表示当日收盘价（收盘后与 price 一致）。
"""

from __future__ import annotations

from typing import Union

import pandas as pd

GAIN_MIN = 3.0
GAIN_MAX = 8.0
SHADOW_RATIO = 1.0
BODY_RATIO = 0.5
MARKET_CAP_LIMIT = 200.0
LIMIT_UP_WINDOW = 20
LIMIT_UP_PCT = 9.9  # 主板涨停幅度 10%，预留浮点容差

Row = Union[pd.Series, dict]


def _f(row: Row, field: str) -> float:
    return float(row[field])


def check_gain(row: Row) -> bool:
    """当日涨幅：3% ≤ (收盘价 - 昨收) / 昨收 ≤ 8%（含边界）。"""
    price = _f(row, "price")
    pre_close = _f(row, "pre_close")
    if pre_close <= 0 or price <= 0:
        return False
    gain = round((price - pre_close) / pre_close * 100, 4)
    return GAIN_MIN <= gain <= GAIN_MAX


def check_upper_shadow(row: Row) -> bool:
    """上影线比率：(最高价 - 收盘价) / 收盘价 > 1%。"""
    close = _f(row, "close")
    high = _f(row, "high")
    if close <= 0:
        return False
    ratio = round((high - close) / close * 100, 4)
    return ratio > SHADOW_RATIO


def check_lower_shadow(row: Row) -> bool:
    """下影线比率：(开盘价 - 最低价) / 收盘价 > 1%。"""
    close = _f(row, "close")
    low = _f(row, "low")
    if close <= 0:
        return False
    ratio = round((open_price(row) - low) / close * 100, 4)
    return ratio > SHADOW_RATIO


def check_body_ratio(row: Row) -> bool:
    """实体比率：|收盘价 - 开盘价| / 收盘价 < 0.5%。"""
    close = _f(row, "close")
    if close <= 0:
        return False
    ratio = round(abs(close - open_price(row)) / close * 100, 4)
    return ratio < BODY_RATIO


def open_price(row: Row) -> float:
    """取开盘价字段。"""
    return _f(row, "open")


def check_market_cap(row: Row) -> bool:
    """总市值 < 200 亿元。"""
    return _f(row, "total_mv") < MARKET_CAP_LIMIT


def check_limit_up(df: pd.DataFrame) -> bool:
    """最近 20 个交易日内存在涨停（收盘涨幅 ≥ 9.9%）。"""
    if df is None or df.empty:
        return False
    tail = df.tail(LIMIT_UP_WINDOW)
    if "pct_change" not in tail.columns:
        return False
    return bool((tail["pct_change"] >= LIMIT_UP_PCT).any())


def check_volume_ratio(row: Row) -> bool:
    """量比 ≥ 2。"""
    return _f(row, "volume_ratio") >= 2.0


def check_turnover(row: Row) -> bool:
    """换手率 ≥ 2%。"""
    return _f(row, "turnover_rate") >= 2.0
