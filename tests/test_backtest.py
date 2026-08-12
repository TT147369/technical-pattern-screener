"""策略回测引擎单元测试。"""

import pandas as pd
import pytest

from screener import backtest as bt


def make_history():
    """构造 30 个交易日历史，含一次符合条件 A 的形态。"""
    rows = []
    base = pd.Timestamp("2026-01-01")
    # 前 20 日平稳走势（含一次涨停背景）
    for i in range(20):
        rows.append({"date": base + pd.Timedelta(days=i), "open": 10.0, "close": 10.0, "high": 10.05, "low": 9.95, "volume": 1e7, "pct_change": 0.0})
    # 第 20 日：涨停背景
    rows.append({"date": base + pd.Timedelta(days=20), "open": 10.0, "close": 11.0, "high": 11.0, "low": 9.95, "volume": 2e7, "pct_change": 10.0})
    # 第 21-23 日：回踩整理
    for i in range(21, 24):
        rows.append({"date": base + pd.Timedelta(days=i), "open": 10.5, "close": 10.5, "high": 10.6, "low": 10.4, "volume": 1e7, "pct_change": -4.5})
    # 第 24 日：形态命中（涨幅5%，上下影线>1%，实体<0.5%）
    rows.append({"date": base + pd.Timedelta(days=24), "open": 10.49, "close": 10.5, "high": 10.62, "low": 10.38, "volume": 5e7, "pct_change": 5.0})
    # 第 25-29 日：上涨（持有期收益为正）
    for i in range(25, 30):
        rows.append({"date": base + pd.Timedelta(days=i), "open": 10.6, "close": 11.0, "high": 11.1, "low": 10.55, "volume": 1e7, "pct_change": 4.0})
    return pd.DataFrame(rows)


class TestStrategyMatches:
    def test_strategy_a_hit_at_index_24(self):
        df = make_history()
        assert bt._strategy_matches(df, 24, "A", float_shares=5e8) is True

    def test_strategy_a_no_hit_on_plain_day(self):
        df = make_history()
        assert bt._strategy_matches(df, 5, "A", float_shares=5e8) is False

    def test_strategy_b_requires_volume_and_turnover(self):
        df = make_history()
        # 第 24 日量比高（5e7 vs 前5日均量约1e7）换手率高
        assert bt._strategy_matches(df, 24, "B", float_shares=5e8) is True

    def test_strategy_b_low_turnover_fails(self):
        df = make_history()
        # 超大盘股（股本极大）换手率低
        assert bt._strategy_matches(df, 24, "B", float_shares=5e11) is False

    def test_zero_close_skipped(self):
        df = make_history()
        df.loc[24, "close"] = 0
        assert bt._strategy_matches(df, 24, "A", float_shares=5e8) is False


class TestVolumeRatio:
    def test_volume_ratio_calculation(self):
        volume = 5e7
        avg5 = 1e7
        assert bt._compute_volume_ratio(volume, avg5) == 5.0

    def test_volume_ratio_none_when_avg_zero(self):
        assert bt._compute_volume_ratio(1e7, 0) is None


class TestTurnover:
    def test_turnover_calculation(self):
        volume = 1e6  # 手（1手=100股）=> 1亿股
        shares = 1e9  # 股
        assert bt._compute_turnover(volume, shares) == 10.0

    def test_turnover_none_when_shares_zero(self):
        assert bt._compute_turnover(1e7, 0) is None


class TestBacktestResult:
    def test_summarize_empty(self):
        r = bt.BacktestResult(strategy="A")
        s = r.summarize()
        assert s["trade_count"] == 0
        assert s["win_rate"] == 0.0

    def test_summarize_statistics(self):
        r = bt.BacktestResult(strategy="A", returns=[10.0, -5.0, 20.0])
        s = r.summarize()
        assert s["trade_count"] == 3
        assert abs(s["avg_return"] - 8.33) < 0.01
        assert abs(s["win_rate"] - 66.67) < 0.01
        assert s["profit_loss_ratio"] == 3.0  # avg_win 15 / avg_loss 5

    def test_summarize_all_losses(self):
        r = bt.BacktestResult(strategy="B", returns=[-10.0, -5.0])
        s = r.summarize()
        assert s["win_rate"] == 0.0
        assert s["profit_loss_ratio"] == 0.0

    def test_summarize_all_wins(self):
        r = bt.BacktestResult(strategy="A", returns=[5.0, 5.0])
        s = r.summarize()
        assert s["win_rate"] == 100.0
        assert s["profit_loss_ratio"] is None


class TestBacktestSymbolLoop:
    def test_run_backtest_for_symbol_collects_returns(self):
        df = make_history()
        returns = []
        bt._run_backtest_for_symbol(df, "A", hold_days=2, float_shares=5e8, returns=returns)
        assert len(returns) == 1
        assert returns[0] > 0
