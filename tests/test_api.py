"""Web 接口测试：验证 /api/screen 与 /api/backtest 的 JSON 响应结构。"""

import json

import pandas as pd
import pytest

from screener import api, datasource


def make_quote_records():
    return pd.DataFrame(
        [
            {
                "symbol": "600001",
                "name": "MatchA",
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
            },
            {
                "symbol": "600002",
                "name": "MatchBOnly",
                "price": 10.3,
                "pre_close": 10.0,
                "open": 10.26,
                "high": 10.42,
                "low": 10.12,
                "close": 10.3,
                "pct_change": 3.0,
                "volume_ratio": 3.0,
                "turnover_rate": 4.0,
                "total_mv": 120.0,
            },
            {
                "symbol": "600003",
                "name": "NoMatch",
                "price": 9.0,
                "pre_close": 10.0,
                "open": 9.5,
                "high": 9.5,
                "low": 8.9,
                "close": 9.0,
                "pct_change": -10.0,
                "volume_ratio": 1.0,
                "turnover_rate": 1.0,
                "total_mv": 500.0,
            },
        ]
    )


def make_history(has_limit_up=True):
    pcts = [10.05, 2.0] if has_limit_up else [9.0, 2.0]
    return pd.DataFrame(
        {"date": pd.date_range("2026-07-01", periods=len(pcts)), "pct_change": pcts}
    )


@pytest.fixture
def mock_datasource(monkeypatch):
    quotes = make_quote_records()
    stock_list = quotes[["symbol", "name"]].copy()

    monkeypatch.setattr(datasource, "get_stock_list", lambda: stock_list)
    monkeypatch.setattr(
        datasource,
        "get_realtime_quote",
        lambda *args, **kwargs: quotes,
    )
    monkeypatch.setattr(
        datasource,
        "get_daily_history",
        lambda symbol, days: make_history(symbol == "600001"),
    )
    return quotes


def test_run_screen_structure(mock_datasource):
    payload = api.run_screen()
    assert set(payload.keys()) == {"results", "summary"}
    results = payload["results"]
    assert set(results.keys()) == {"A", "B"}
    assert payload["summary"]["strategy_a_hits"] == 1
    assert payload["summary"]["strategy_b_hits"] == 2
    symbols_a = [r["symbol"] for r in results["A"]]
    assert "600001" in symbols_a
    symbols_b = [r["symbol"] for r in results["B"]]
    assert "600001" in symbols_b and "600002" in symbols_b


def test_run_screen_limit(mock_datasource):
    payload = api.run_screen(limit=1)
    assert payload["summary"]["total_stocks"] == 1


def test_run_screen_json_serializable(mock_datasource):
    payload = api.run_screen()
    json.dumps(payload, ensure_ascii=False)


def test_run_screen_with_fundamental_filters(mock_datasource, monkeypatch):
    from screener import fundamental

    monkeypatch.setattr(
        fundamental,
        "get_financial_indicators",
        lambda symbol: {"roe": 12.0, "profit_growth": 15.0} if symbol == "600001" else {},
    )
    payload = api.run_screen(min_roe=10.0)
    results_a = payload["results"]["A"]
    assert len(results_a) == 1
    assert results_a[0]["roe"] == 12.0


def test_run_backtest_summary(mock_datasource, monkeypatch):
    from screener import backtest as backtest_module

    monkeypatch.setattr(backtest_module, "run_backtest_all", lambda **kwargs: {
        "A": {"trade_count": 3, "avg_return": 1.5, "win_rate": 66.67, "profit_loss_ratio": 2.0},
        "B": {"trade_count": 1, "avg_return": -0.5, "win_rate": 0.0, "profit_loss_ratio": 0.0},
    })
    payload = api.run_backtest_summary(hold_days=5)
    assert set(payload["results"].keys()) == {"A", "B"}


def test_to_jsonable_drops_nonlisted_columns(mock_datasource):
    rows = [{"symbol": "600001", "name": "X", "extra_field": "secret"}]
    out = api._to_jsonable(rows, ["symbol", "name"])
    assert len(out) == 1
    assert "extra_field" not in out[0]
    assert out[0]["symbol"] == "600001"


def test_to_jsonable_nan_becomes_none(mock_datasource):
    rows = [{"symbol": "600001", "name": "X", "score": float("nan")}]
    out = api._to_jsonable(rows, ["symbol", "name", "score"])
    assert out[0]["score"] is None


def test_read_static_path_traversal_blocked(tmp_path):
    with pytest.raises(FileNotFoundError):
        api._read_static("../../etc/passwd", str(tmp_path))
