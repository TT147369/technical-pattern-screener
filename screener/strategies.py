"""策略编排模块：组合共享筛选逻辑与各自活跃度判定。

条件 A：形态条件 + 近 20 日涨停背景 + 排除规则
条件 B：形态条件 + 量比 ≥ 2 且换手率 ≥ 2% + 排除规则
"""

from __future__ import annotations

from typing import Dict, Optional

import pandas as pd

from screener import screener_logic as sl

STRATEGY_A = "A"
STRATEGY_B = "B"


def _shadow_metrics(row) -> Dict[str, float]:
    """计算形态比率（百分比）供结果输出使用。"""
    close = float(row["close"])
    if close <= 0:
        return {"upper_shadow_ratio": float("nan"), "lower_shadow_ratio": float("nan"), "body_ratio": float("nan")}
    return {
        "upper_shadow_ratio": round((float(row["high"]) - close) / close * 100, 4),
        "lower_shadow_ratio": round((sl.open_price(row) - float(row["low"])) / close * 100, 4),
        "body_ratio": round(abs(close - sl.open_price(row)) / close * 100, 4),
    }


def _base_result(row) -> Dict[str, object]:
    metrics = _shadow_metrics(row)
    gain = round((float(row["price"]) - float(row["pre_close"])) / float(row["pre_close"]) * 100, 4)
    return {
        "symbol": row["symbol"],
        "name": row["name"],
        "price": float(row["price"]),
        "gain": gain,
        "market_cap": float(row["total_mv"]),
        "upper_shadow_ratio": metrics["upper_shadow_ratio"],
        "lower_shadow_ratio": metrics["lower_shadow_ratio"],
        "body_ratio": metrics["body_ratio"],
    }


def _passes_shared_conditions(row) -> bool:
    """两套策略共享的形态与排除条件。"""
    checks = [
        sl.check_gain(row),
        sl.check_upper_shadow(row),
        sl.check_lower_shadow(row),
        sl.check_body_ratio(row),
        sl.check_market_cap(row),
    ]
    return all(checks)


def prefilter(row) -> bool:
    """快速预筛：共享形态与排除条件（不含活跃度判定）。

    用于在拉取历史 K 线前过滤大部分股票，减少网络请求。
    """
    return _passes_shared_conditions(row)


def run_strategy_a(row, history: Optional[pd.DataFrame]) -> Optional[Dict[str, object]]:
    """条件 A：共享条件 + 近 20 日涨停背景。

    返回结果记录，不满足任一条件时返回 None。
    """
    if not _passes_shared_conditions(row):
        return None
    if not sl.check_limit_up(history):
        return None
    result = _base_result(row)
    result["strategy"] = STRATEGY_A
    if history is not None and not history.empty and "date" in history.columns:
        limit_dates = history.loc[
            history["pct_change"] >= sl.LIMIT_UP_PCT, "date"
        ].tolist()
        result["limit_up_dates"] = ",".join(str(d) for d in limit_dates)
    else:
        result["limit_up_dates"] = ""
    return result


def run_strategy_b(row) -> Optional[Dict[str, object]]:
    """条件 B：共享条件 + 量比 ≥ 2 且换手率 ≥ 2%。

    返回结果记录，不满足任一条件时返回 None。
    """
    if not _passes_shared_conditions(row):
        return None
    if not sl.check_volume_ratio(row):
        return None
    if not sl.check_turnover(row):
        return None
    result = _base_result(row)
    result["strategy"] = STRATEGY_B
    result["volume_ratio"] = float(row["volume_ratio"])
    result["turnover_rate"] = float(row["turnover_rate"])
    return result
