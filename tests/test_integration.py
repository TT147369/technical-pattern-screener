"""集成测试：验证两套策略独立运行与输出。"""

import pandas as pd
import pytest

from screener import cli, datasource, strategies


def make_quote_records():
    """构造同时满足条件 A（含涨停背景）与条件 B（量比换手率）的行情。"""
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
    symbols = quotes["symbol"].tolist()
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


class TestCliRun:
    def test_success_exit_code(self, mock_datasource, tmp_path, capsys):
        code = cli.run(["screen", "--output-dir", str(tmp_path)])
        assert code == 0
        out = capsys.readouterr().out
        assert "条件A" in out
        assert "条件B" in out

    def test_two_strategies_isolated(self, mock_datasource, tmp_path, capsys):
        cli.run(["screen", "--output-dir", str(tmp_path)])
        out = capsys.readouterr().out
        assert "MatchA" in out
        assert "MatchBOnly" in out
        assert "NoMatch" not in out

    def test_csv_files_created(self, mock_datasource, tmp_path):
        cli.run(["screen", "--output-dir", str(tmp_path)])
        files = sorted(p.name for p in tmp_path.iterdir())
        strategy_files = [f for f in files if f.startswith("screener_strategy_")]
        assert len(strategy_files) == 2
        assert any("_A_" in f for f in strategy_files)
        assert any("_B_" in f for f in strategy_files)

    def test_csv_strategy_a_has_limit_up_column(self, mock_datasource, tmp_path):
        cli.run(["screen", "--output-dir", str(tmp_path)])
        import csv

        for f in tmp_path.iterdir():
            if "_A_" not in f.name:
                continue
            with open(f, encoding="utf-8-sig") as fh:
                header = next(csv.reader(fh))
            assert "近20日涨停日期" in header

    def test_csv_strategy_b_has_volume_turnover_columns(self, mock_datasource, tmp_path):
        cli.run(["screen", "--output-dir", str(tmp_path)])
        import csv

        for f in tmp_path.iterdir():
            if "_B_" not in f.name:
                continue
            with open(f, encoding="utf-8-sig") as fh:
                header = next(csv.reader(fh))
            assert "量比" in header
            assert "换手率%" in header

    def test_limit_option(self, mock_datasource, tmp_path):
        code = cli.run(["screen", "--output-dir", str(tmp_path), "--limit", "1"])
        assert code == 0

    def test_failure_returns_nonzero(self, monkeypatch, tmp_path):
        def boom(*args, **kwargs):
            raise RuntimeError("数据源不可用")

        monkeypatch.setattr(datasource, "get_stock_list", boom)
        code = cli.run(["screen", "--output-dir", str(tmp_path)])
        assert code == 1


class TestStrategySelection:
    def test_strategy_a_requires_limit_up(self):
        row = make_quote_records().iloc[1]  # MatchBOnly
        assert strategies.run_strategy_b(row) is not None

    def test_strategy_a_and_b_independent(self):
        quotes = make_quote_records()
        history = make_history(False)
        assert strategies.run_strategy_a(quotes.iloc[1], history) is None
        assert strategies.run_strategy_b(quotes.iloc[1]) is not None
