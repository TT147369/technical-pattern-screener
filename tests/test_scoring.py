"""打分排序模块单元测试。"""

import pytest

from screener.scoring import ScoreCalculator, rank_results


def make_result(strategy="A", **overrides):
    base = {
        "strategy": strategy,
        "symbol": "600000",
        "name": "Test",
        "gain": 5.0,
        "volume_ratio": 3.0,
        "turnover_rate": 4.0,
        "market_cap": 100.0,
        "limit_up_dates": "2026-08-01",
    }
    base.update(overrides)
    return base


class TestScoreCalculator:
    def test_score_within_range(self):
        results = [make_result(), make_result(symbol="600001")]
        calc = ScoreCalculator(results, "A")
        scored = calc.score_stock(results[0])
        assert 0 <= scored["score"] <= 100
        assert set(scored["score_breakdown"]) == {
            "gain",
            "volume_ratio",
            "turnover_rate",
            "market_cap",
            "limit_up_strength",
        }

    def test_higher_activity_scores_higher(self):
        results = [
            make_result(symbol="1", gain=5.0, volume_ratio=8.0, turnover_rate=10.0),
            make_result(symbol="2", gain=5.0, volume_ratio=2.0, turnover_rate=2.0),
        ]
        calc = ScoreCalculator(results, "B")
        s1 = calc.score_stock(results[0])["score"]
        s2 = calc.score_stock(results[1])["score"]
        assert s1 > s2

    def test_smaller_cap_scores_higher(self):
        results = [
            make_result(symbol="1", market_cap=30.0),
            make_result(symbol="2", market_cap=180.0),
        ]
        calc = ScoreCalculator(results, "B")
        s1 = calc.score_stock(results[0])["score"]
        s2 = calc.score_stock(results[1])["score"]
        assert s1 > s2

    def test_strategy_b_uses_neutral_limit_up(self):
        results = [make_result(strategy="B")]
        calc = ScoreCalculator(results, "B")
        dims = calc.score_stock(results[0])["score_breakdown"]
        assert dims["limit_up_strength"] == 0.5

    def test_strategy_a_limit_up_dates_boosts(self):
        results = [
            make_result(symbol="1", limit_up_dates="2026-08-01,2026-08-02"),
            make_result(symbol="2", limit_up_dates=""),
        ]
        calc = ScoreCalculator(results, "A")
        s1 = calc.score_stock(results[0])["score"]
        s2 = calc.score_stock(results[1])["score"]
        assert s1 > s2

    def test_missing_fields_use_median(self):
        results = [make_result(volume_ratio=None, turnover_rate=None)]
        calc = ScoreCalculator(results, "B")
        scored = calc.score_stock(results[0])
        assert scored["score"] >= 0

    def test_nan_fields_use_median(self):
        results = [make_result(volume_ratio=float("nan"))]
        calc = ScoreCalculator(results, "B")
        scored = calc.score_stock(results[0])
        assert scored["score"] >= 0


class TestRankResults:
    def test_sorted_descending(self):
        results = [
            make_result(symbol="1", volume_ratio=8.0, turnover_rate=10.0),
            make_result(symbol="2", volume_ratio=2.0, turnover_rate=2.0),
        ]
        ranked = rank_results(results)
        assert [r["symbol"] for r in ranked] == ["1", "2"]
        assert ranked[0]["score"] >= ranked[1]["score"]

    def test_top_n_truncation(self):
        results = [make_result(symbol=str(i)) for i in range(5)]
        ranked = rank_results(results, top_n=3)
        assert len(ranked) == 3

    def test_top_n_none_returns_all(self):
        results = [make_result(symbol=str(i)) for i in range(5)]
        ranked = rank_results(results)
        assert len(ranked) == 5

    def test_empty_results(self):
        assert rank_results([]) == []

    def test_does_not_mutate_input(self):
        results = [make_result(symbol="1", volume_ratio=8.0)]
        original_symbol = results[0]["symbol"]
        rank_results(results)
        assert results[0]["symbol"] == original_symbol
        assert "score" not in results[0]

    def test_strategy_a_and_b_independent_scoring(self):
        a_results = [
            make_result(
                strategy="A",
                limit_up_dates="2026-08-01,2026-08-02,2026-08-03,2026-08-04,2026-08-05",
            )
        ]
        b_results = [make_result(strategy="B")]
        ranked_a = rank_results(a_results)
        ranked_b = rank_results(b_results)
        assert ranked_a[0]["score"] > ranked_b[0]["score"]
