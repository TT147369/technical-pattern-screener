"""结果输出模块单元测试。"""

import csv
import os

import pytest

from screener.output import COLUMN_LABELS, STRATEGY_COLUMNS, print_results, save_csv


def make_result(strategy="A", **overrides):
    base = {
        "A": {
            "strategy": "A",
            "symbol": "600000",
            "name": "TestStock",
            "price": 10.4,
            "gain": 4.0,
            "market_cap": 150.0,
            "upper_shadow_ratio": 1.44,
            "lower_shadow_ratio": 1.44,
            "body_ratio": 0.48,
            "limit_up_dates": "2026-08-01",
        },
        "B": {
            "strategy": "B",
            "symbol": "600000",
            "name": "TestStock",
            "price": 10.4,
            "gain": 4.0,
            "market_cap": 150.0,
            "upper_shadow_ratio": 1.44,
            "lower_shadow_ratio": 1.44,
            "body_ratio": 0.48,
            "volume_ratio": 2.5,
            "turnover_rate": 3.0,
        },
    }[strategy]
    base.update(overrides)
    return base


class TestPrintResults:
    def test_empty_results_print_message(self, capsys):
        print_results("A", [])
        out = capsys.readouterr().out
        assert "无符合条件的股票" in out

    def test_results_print_headers(self, capsys):
        print_results("A", [make_result("A")])
        out = capsys.readouterr().out
        assert COLUMN_LABELS["symbol"] in out
        assert "TestStock" in out

    def test_unsupported_strategy_raises(self):
        with pytest.raises(KeyError):
            print_results("C", [])


class TestSaveCsv:
    def test_save_csv_creates_file(self, tmp_path):
        path = save_csv("A", [make_result("A")], str(tmp_path))
        assert os.path.exists(path)
        assert f"strategy_A_" in path

    def test_save_csv_columns(self, tmp_path):
        path = save_csv("B", [make_result("B")], str(tmp_path))
        with open(path, encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader)
            row = next(reader)
        assert list(COLUMN_LABELS[c] for c in STRATEGY_COLUMNS["B"]) == header
        assert row[1] == "600000"
        assert row[3] == ""  # score（测试数据未打分时为空）
        assert row[10] == "2.50"  # volume_ratio
        assert row[11] == "3.00"  # turnover_rate

    def test_save_csv_empty_results(self, tmp_path):
        path = save_csv("A", [], str(tmp_path))
        with open(path, encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader)
            rows = list(reader)
        assert list(COLUMN_LABELS[c] for c in STRATEGY_COLUMNS["A"]) == header
        assert rows == []

    def test_save_csv_creates_dir(self, tmp_path):
        target = str(tmp_path / "nested" / "dir")
        path = save_csv("A", [make_result("A")], target)
        assert os.path.exists(path)

    def test_unsupported_strategy_raises(self, tmp_path):
        with pytest.raises(KeyError):
            save_csv("C", [], str(tmp_path))
