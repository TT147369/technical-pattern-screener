"""共享筛选逻辑单元测试。"""

import pandas as pd
import pytest

from screener import screener_logic as sl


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


class TestCheckGain:
    def test_normal_gain_passes(self):
        assert sl.check_gain(make_row()) is True

    def test_lower_bound_inclusive(self):
        row = make_row(price=10.3, close=10.3)
        assert sl.check_gain(row) is True

    def test_upper_bound_inclusive(self):
        row = make_row(price=10.8, close=10.8)
        assert sl.check_gain(row) is True

    def test_below_min_excluded(self):
        row = make_row(price=10.29, close=10.29)
        assert sl.check_gain(row) is False

    def test_above_max_excluded(self):
        row = make_row(price=10.81, close=10.81)
        assert sl.check_gain(row) is False

    def test_zero_pre_close_skipped(self):
        row = make_row(pre_close=0)
        assert sl.check_gain(row) is False


class TestCheckUpperShadow:
    def test_shadow_above_threshold_passes(self):
        row = make_row(high=10.55, close=10.4)
        assert sl.check_upper_shadow(row) is True

    def test_shadow_equal_threshold_fails(self):
        row = make_row(high=10.504, close=10.4)
        assert sl.check_upper_shadow(row) is False

    def test_shadow_below_threshold_fails(self):
        row = make_row(high=10.45, close=10.4)
        assert sl.check_upper_shadow(row) is False


class TestCheckLowerShadow:
    def test_lower_shadow_above_threshold_passes(self):
        row = make_row(open=10.05, low=9.90, close=10.4)
        assert sl.check_lower_shadow(row) is True

    def test_lower_shadow_equal_threshold_fails(self):
        row = make_row(open=10.104, low=10.0, close=10.4)
        assert sl.check_lower_shadow(row) is False

    def test_lower_shadow_below_threshold_fails(self):
        row = make_row(open=10.1, low=10.05, close=10.4)
        assert sl.check_lower_shadow(row) is False


class TestCheckBodyRatio:
    def test_body_below_threshold_passes(self):
        row = make_row(open=10.35, close=10.4)
        assert sl.check_body_ratio(row) is True

    def test_body_equal_threshold_fails(self):
        row = make_row(open=10.348, close=10.4)
        assert sl.check_body_ratio(row) is False

    def test_bearish_candle_abs_passes(self):
        row = make_row(open=10.45, close=10.4)
        assert sl.check_body_ratio(row) is True

    def test_body_too_large_fails(self):
        row = make_row(open=10.2, close=10.4)
        assert sl.check_body_ratio(row) is False


class TestCheckMarketCap:
    def test_cap_below_limit_passes(self):
        assert sl.check_market_cap(make_row(total_mv=199.99)) is True

    def test_cap_equal_limit_excluded(self):
        assert sl.check_market_cap(make_row(total_mv=200.0)) is False

    def test_cap_above_limit_excluded(self):
        assert sl.check_market_cap(make_row(total_mv=200.01)) is False


class TestCheckLimitUp:
    def test_limit_up_within_window_passes(self):
        df = pd.DataFrame({"pct_change": [2.0, 10.05, 1.5]})
        assert sl.check_limit_up(df) is True

    def test_no_limit_up_within_window_fails(self):
        df = pd.DataFrame({"pct_change": [2.0, 9.89, 1.5]})
        assert sl.check_limit_up(df) is False

    def test_only_window_considered(self):
        df = pd.DataFrame({"pct_change": [10.05] + [1.0] * 20})
        assert sl.check_limit_up(df) is False

    def test_empty_data_fails(self):
        assert sl.check_limit_up(pd.DataFrame()) is False
        assert sl.check_limit_up(None) is False

    def test_missing_pct_column_fails(self):
        df = pd.DataFrame({"close": [10.0] * 5})
        assert sl.check_limit_up(df) is False


class TestCheckVolumeRatio:
    def test_volume_ratio_above_threshold_passes(self):
        assert sl.check_volume_ratio(make_row(volume_ratio=2.5)) is True

    def test_volume_ratio_equal_threshold_passes(self):
        assert sl.check_volume_ratio(make_row(volume_ratio=2.0)) is True

    def test_volume_ratio_below_threshold_excluded(self):
        assert sl.check_volume_ratio(make_row(volume_ratio=1.99)) is False

    def test_volume_ratio_missing_excluded(self):
        row = make_row(volume_ratio=float("nan"))
        assert sl.check_volume_ratio(row) is False


class TestCheckTurnover:
    def test_turnover_above_threshold_passes(self):
        assert sl.check_turnover(make_row(turnover_rate=2.5)) is True

    def test_turnover_equal_threshold_passes(self):
        assert sl.check_turnover(make_row(turnover_rate=2.0)) is True

    def test_turnover_below_threshold_excluded(self):
        assert sl.check_turnover(make_row(turnover_rate=1.99)) is False

    def test_turnover_missing_excluded(self):
        row = make_row(turnover_rate=float("nan"))
        assert sl.check_turnover(row) is False


class TestSeriesRow:
    def test_supports_pandas_series_input(self):
        series = pd.Series(make_row())
        assert sl.check_gain(series) is True
        assert sl.check_upper_shadow(series) is True
        assert sl.check_lower_shadow(series) is True
        assert sl.check_body_ratio(series) is True
        assert sl.check_market_cap(series) is True
        assert sl.check_volume_ratio(series) is True
        assert sl.check_turnover(series) is True
