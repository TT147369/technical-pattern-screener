"""基本面模块单元测试。"""

import pandas as pd
import pytest

from screener import fundamental as fd


def make_result(symbol="600000", pe=None, **overrides):
    base = {"symbol": symbol, "name": "Test", "pe": pe}
    base.update(overrides)
    return base


class TestParseFinancialPage:
    def test_extracts_roe_and_growth(self):
        html = """
        <html><body>
        <table>
          <tr><th>报告日期</th><th>2025-12-31</th></tr>
          <tr><td>净资产收益率(%)</td><td>12.34</td></tr>
          <tr><td>加权净资产收益率(%)</td><td>13.56</td></tr>
          <tr><td>净利润增长率(%)</td><td>25.5</td></tr>
        </table>
        </body></html>
        """
        result = fd._parse_financial_page(html)
        assert result["roe"] == 12.34
        assert result["profit_growth"] == 25.5

    def test_missing_values_none(self):
        html = """
        <table>
          <tr><td>净资产收益率(%)</td><td>--</td></tr>
          <tr><td>净利润增长率(%)</td><td>--</td></tr>
        </table>
        """
        result = fd._parse_financial_page(html)
        assert result["roe"] is None
        assert result["profit_growth"] is None

    def test_empty_html(self):
        result = fd._parse_financial_page("<html></html>")
        assert result["roe"] is None
        assert result["profit_growth"] is None


class TestFilterByFundamental:
    def test_no_thresholds_keeps_all(self, monkeypatch):
        monkeypatch.setattr(fd, "get_financial_indicators", lambda s: {"roe": 10.0, "profit_growth": 20.0})
        results = [make_result("600000"), make_result("600001")]
        filtered = fd.filter_by_fundamental(results)
        assert len(filtered) == 2

    def test_min_roe_filters(self, monkeypatch):
        monkeypatch.setattr(
            fd,
            "get_financial_indicators",
            lambda s: {"roe": 10.0 if s == "600000" else 3.0, "profit_growth": 20.0},
        )
        results = [make_result("600000"), make_result("600001")]
        filtered = fd.filter_by_fundamental(results, min_roe=5.0)
        assert [r["symbol"] for r in filtered] == ["600000"]

    def test_min_profit_growth_filters(self, monkeypatch):
        monkeypatch.setattr(
            fd,
            "get_financial_indicators",
            lambda s: {"roe": 10.0, "profit_growth": 30.0 if s == "600000" else 1.0},
        )
        results = [make_result("600000"), make_result("600001")]
        filtered = fd.filter_by_fundamental(results, min_profit_growth=5.0)
        assert [r["symbol"] for r in filtered] == ["600000"]

    def test_max_pe_filters(self, monkeypatch):
        monkeypatch.setattr(fd, "get_financial_indicators", lambda s: {"roe": 10.0, "profit_growth": 20.0})
        results = [make_result("600000", pe=8.0), make_result("600001", pe=50.0)]
        filtered = fd.filter_by_fundamental(results, max_pe=30.0)
        assert [r["symbol"] for r in filtered] == ["600000"]

    def test_negative_pe_excluded_when_max_pe(self, monkeypatch):
        monkeypatch.setattr(fd, "get_financial_indicators", lambda s: {"roe": 10.0, "profit_growth": 20.0})
        results = [make_result("600000", pe=-5.0)]
        filtered = fd.filter_by_fundamental(results, max_pe=30.0)
        assert filtered == []

    def test_missing_indicators_skipped_not_excluded(self, monkeypatch):
        monkeypatch.setattr(fd, "get_financial_indicators", lambda s: {})
        results = [make_result("600000")]
        filtered = fd.filter_by_fundamental(results, min_roe=5.0, min_profit_growth=10.0)
        assert len(filtered) == 1

    def test_pe_fallback_from_dynamic_pe(self, monkeypatch):
        monkeypatch.setattr(fd, "get_financial_indicators", lambda s: {"roe": 10.0, "profit_growth": 20.0})
        results = [make_result("600000", pe=None, dynamic_pe=12.0)]
        filtered = fd.filter_by_fundamental(results, max_pe=30.0)
        assert len(filtered) == 1
        assert filtered[0]["pe"] == 12.0


class TestRealInterface:
    def test_parse_real_600000_page(self):
        """用真实新浪财务页面验证解析（网络可用时）。"""
        import requests

        try:
            resp = requests.get(
                "https://money.finance.sina.com.cn/corp/go.php/vFD_FinancialGuideLine/"
                "stockid/600000/ctrl/2025/displaytype/4.phtml",
                headers=fd.SINA_HEADERS,
                timeout=15,
            )
            resp.raise_for_status()
        except Exception:
            pytest.skip("网络不可用")
        resp.encoding = "gbk"
        result = fd._parse_financial_page(resp.text)
        assert "roe" in result
        assert "profit_growth" in result
