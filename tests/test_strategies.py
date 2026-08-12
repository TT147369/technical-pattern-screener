"""策略编排模块单元测试。"""

import pandas as pd

from screener import strategies as st


def make_row(**overrides):
    base = {
        "symbol": "600000",
        "name": "TestStock",
        "price": 10.4,
        "pre_close": 10.0,
        "open": 10.35,
        "high": 10.55,
        "low": 10.20,
        "close": 10.4,
        "pct_change": 4.0,
        "volume_ratio": 2.5,
        "turnover_rate": 3.0,
        "total_mv": 150.0,
    }
    base.update(overrides)
    return base


def make_history(pcts):
    dates = pd.date_range("2026-07-01", periods=len(pcts), freq="D")
    return pd.DataFrame({"date": dates, "pct_change": pcts})


class TestRunStrategyA:
    def test_full_match_returns_result(self):
        history = make_history([10.05, 2.0])
        result = st.run_strategy_a(make_row(), history)
        assert result is not None
        assert result["strategy"] == "A"
        assert result["symbol"] == "600000"

    def test_no_limit_up_in_window_excluded(self):
        history = make_history([9.89, 2.0])
        assert st.run_strategy_a(make_row(), history) is None

    def test_shared_condition_fail_excluded(self):
        history = make_history([10.05, 2.0])
        row = make_row(price=12.0, close=12.0)  # 涨幅 20%
        assert st.run_strategy_a(row, history) is None

    def test_limit_up_dates_collected(self):
        history = make_history([10.05, 2.0, 10.1])
        result = st.run_strategy_a(make_row(), history)
        assert result["limit_up_dates"].count(",") >= 0
        assert result["limit_up_dates"] != ""

    def test_none_history_excluded(self):
        assert st.run_strategy_a(make_row(), None) is None

    def test_empty_history_excluded(self):
        assert st.run_strategy_a(make_row(), pd.DataFrame()) is None


class TestRunStrategyB:
    def test_full_match_returns_result(self):
        result = st.run_strategy_b(make_row())
        assert result is not None
        assert result["strategy"] == "B"
        assert result["volume_ratio"] == 2.5
        assert result["turnover_rate"] == 3.0

    def test_volume_ratio_low_excluded(self):
        row = make_row(volume_ratio=1.5)
        assert st.run_strategy_b(row) is None

    def test_turnover_low_excluded(self):
        row = make_row(turnover_rate=1.5)
        assert st.run_strategy_b(row) is None

    def test_shared_condition_fail_excluded(self):
        row = make_row(high=10.42, close=10.4)  # 上影线不足
        assert st.run_strategy_b(row) is None

    def test_cap_over_limit_excluded(self):
        row = make_row(total_mv=250.0)
        assert st.run_strategy_b(row) is None


class TestStrategyIsolation:
    def test_a_requires_limit_up_b_does_not(self):
        history = make_history([2.0])
        row = make_row()
        assert st.run_strategy_a(row, history) is None
        assert st.run_strategy_b(row) is not None

    def test_b_requires_volume_turnover_a_does_not(self):
        history = make_history([10.05])
        row = make_row(volume_ratio=1.0, turnover_rate=0.5)
        assert st.run_strategy_b(row) is None
        assert st.run_strategy_a(row, history) is not None


class TestBaseResultFields:
    def test_result_contains_expected_fields(self):
        result = st.run_strategy_b(make_row())
        for field in [
            "symbol",
            "name",
            "price",
            "gain",
            "market_cap",
            "upper_shadow_ratio",
            "lower_shadow_ratio",
            "body_ratio",
            "strategy",
        ]:
            assert field in result

    def test_gain_ratio_correct(self):
        result = st.run_strategy_b(
            make_row(price=10.5, close=10.5, open=10.47, high=10.61)
        )
        assert abs(result["gain"] - 5.0) < 1e-6

    def test_shadow_ratios_correct(self):
        result = st.run_strategy_b(make_row())
        assert result["upper_shadow_ratio"] > 1.0
        assert result["lower_shadow_ratio"] > 1.0
        assert result["body_ratio"] < 0.5
