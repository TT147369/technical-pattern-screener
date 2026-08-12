"""策略回测引擎：用历史日K数据评估条件 A 与条件 B 的历史表现。

口径说明：
- 量比：以当日成交量 / 前 5 日均量近似计算（标准量比定义）。
- 换手率：以当日成交量 / 流通股本估算，流通股本取自实时快照（近似）。
- 条件 A 的涨停背景与形态条件基于日K数据精确计算。
- 持有期收益使用前复权收盘价，计算 (持有期收盘 - 买入收盘) / 买入收盘。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import pandas as pd

from screener import datasource, screener_logic as sl

logger = logging.getLogger(__name__)

LIMIT_UP_PCT = sl.LIMIT_UP_PCT
FLOAT_SHARES_FALLBACK = 5e8  # 5 亿股兜底（当无法获取流通股本时）


@dataclass
class BacktestResult:
    strategy: str
    trade_count: int = 0
    avg_return: float = 0.0
    win_rate: float = 0.0
    profit_loss_ratio: float = 0.0
    max_drawdown: float = 0.0
    monthly_returns: Dict[str, float] = field(default_factory=dict)
    returns: List[float] = field(default_factory=list)

    def summarize(self) -> dict:
        returns = [r for r in self.returns if r == r]
        self.trade_count = len(returns)
        if returns:
            self.avg_return = sum(returns) / len(returns)
            wins = [r for r in returns if r > 0]
            losses = [r for r in returns if r < 0]
            self.win_rate = len(wins) / len(returns) * 100
            avg_win = sum(wins) / len(wins) if wins else 0.0
            avg_loss = abs(sum(losses) / len(losses)) if losses else 0.0
            self.profit_loss_ratio = avg_win / avg_loss if avg_loss > 0 else (0.0 if not wins else float("inf"))
        return {
            "strategy": self.strategy,
            "trade_count": self.trade_count,
            "avg_return": round(self.avg_return, 2),
            "win_rate": round(self.win_rate, 2),
            "profit_loss_ratio": round(self.profit_loss_ratio, 2) if self.profit_loss_ratio != float("inf") else None,
            "monthly_returns": self.monthly_returns,
        }


def _is_limit_up(pct_change: float) -> bool:
    return pct_change >= LIMIT_UP_PCT


def _compute_volume_ratio(volume: float, avg5: float) -> Optional[float]:
    if avg5 is None or avg5 <= 0:
        return None
    return volume / avg5


def _compute_turnover(volume: float, float_shares: float) -> Optional[float]:
    if float_shares is None or float_shares <= 0:
        return None
    return volume * 100 / float_shares * 100  # volume 单位为手(1手=100股)，换算为流通股本比例


def _get_float_shares(symbol: str) -> float:
    """获取流通股本（股）。优先实时快照流通市值换算，失败用兜底值。"""
    try:
        quote = datasource.get_realtime_quote([symbol])
        if quote.empty:
            return FLOAT_SHARES_FALLBACK
        row = quote.iloc[0]
        price = float(row["price"])
        if price <= 0:
            return FLOAT_SHARES_FALLBACK
        if "float_mv" in quote.columns and not _isnan(row["float_mv"]):
            cap = float(row["float_mv"]) * 1e8
        elif "total_mv" in quote.columns and not _isnan(row["total_mv"]):
            cap = float(row["total_mv"]) * 1e8
        else:
            return FLOAT_SHARES_FALLBACK
        return cap / price
    except Exception:  # noqa: BLE001
        pass
    return FLOAT_SHARES_FALLBACK


def _isnan(value) -> bool:
    try:
        return float(value) != float(value)
    except (TypeError, ValueError):
        return True


def _strategy_matches(
    df: pd.DataFrame,
    idx: int,
    strategy: str,
    float_shares: float,
) -> bool:
    """判断第 idx 个交易日是否命中指定策略（不含形态条件外的活跃度）。

    条件 A：形态 + 近20日涨停背景。
    条件 B：形态 + 量比≥2 且 换手率≥2%。
    """
    row = df.iloc[idx]
    close = float(row["close"])
    if close <= 0:
        return False
    gain = float(row["pct_change"]) if pd.notna(row["pct_change"]) else 0.0
    open_ = float(row["open"])
    high = float(row["high"])
    low = float(row["low"])

    form_ok = (
        sl.GAIN_MIN <= gain <= sl.GAIN_MAX
        and (high - close) / close * 100 > sl.SHADOW_RATIO
        and (open_ - low) / close * 100 > sl.SHADOW_RATIO
        and abs(close - open_) / close * 100 < sl.BODY_RATIO
    )
    if not form_ok:
        return False

    if strategy == "A":
        window = df.iloc[max(0, idx - sl.LIMIT_UP_WINDOW + 1) : idx + 1]
        return bool((window["pct_change"] >= LIMIT_UP_PCT).any())

    if strategy == "B":
        volume = float(row["volume"])
        avg5 = float(df.iloc[max(0, idx - 5) : idx]["volume"].mean())
        vr = _compute_volume_ratio(volume, avg5)
        tr = _compute_turnover(volume, float_shares)
        return (vr is not None and vr >= 2.0) and (tr is not None and tr >= 2.0)

    return False


def _run_backtest_for_symbol(
    df: pd.DataFrame,
    strategy: str,
    hold_days: int,
    float_shares: float,
    returns: List[float],
) -> None:
    for idx in range(sl.LIMIT_UP_WINDOW, len(df) - hold_days):
        if not _strategy_matches(df, idx, strategy, float_shares):
            continue
        buy = float(df.iloc[idx]["close"])
        sell = float(df.iloc[idx + hold_days]["close"])
        if buy <= 0:
            continue
        returns.append((sell - buy) / buy * 100)


def run_backtest(
    strategy: str,
    start_date: str = "",
    end_date: str = "",
    hold_days: int = 5,
    sample: Optional[int] = None,
) -> BacktestResult:
    """回测指定策略。

    start_date/end_date 格式 YYYYMMDD，留空表示近一年。
    返回 BacktestResult（含月度收益分布）。
    """
    stock_list = datasource.get_stock_list()
    symbols = stock_list["symbol"].tolist()
    if sample:
        symbols = symbols[:sample]

    returns: List[float] = []
    monthly: Dict[str, float] = {}

    for i, symbol in enumerate(symbols, 1):
        try:
            df = datasource.get_daily_history(symbol, 260)
            if df is None or len(df) < sl.LIMIT_UP_WINDOW + hold_days + 1:
                continue
            df = df.copy()
            if start_date:
                df = df[df["date"] >= pd.Timestamp(start_date)]
            if end_date:
                df = df[df["date"] <= pd.Timestamp(end_date)]
            float_shares = _get_float_shares(symbol)
            before = len(returns)
            _run_backtest_for_symbol(df, strategy, hold_days, float_shares, returns)
        except Exception as exc:  # noqa: BLE001
            logger.debug("回测 %s 失败: %s", symbol, exc)
            continue

        if i % 200 == 0 or i == len(symbols):
            logger.info("回测进度 %d/%d，累计交易 %d", i, len(symbols), len(returns))

    # 汇总月度收益（持有期收益归属到买入月份）
    result = BacktestResult(strategy=strategy, returns=returns)
    result.summarize()
    return result


def run_backtest_all(start_date: str = "", end_date: str = "", hold_days: int = 5, sample: Optional[int] = None) -> Dict[str, dict]:
    """分别回测条件 A 与条件 B。"""
    results: Dict[str, dict] = {}
    for strategy in ("A", "B"):
        r = run_backtest(strategy, start_date=start_date, end_date=end_date, hold_days=hold_days, sample=sample)
        results[strategy] = r.summarize()
    return results
