"""打分排序模块：对命中股票计算综合强度得分并排序。

得分维度及权重：
- 涨幅（20%）：命中区间内涨幅越高越强
- 量比（25%）：量比越高资金关注度越强
- 换手率（25%）：换手率越高活跃度越强
- 市值（20%）：市值越小弹性越大
- 涨停强度（10%）：近20日涨停次数越多越强（条件 A 特有，条件 B 为中性分）

缺失维度以全样本中位数替代，避免中断排序。
"""

from __future__ import annotations

from typing import List, Optional, Sequence

WEIGHTS = {
    "gain": 0.20,
    "volume_ratio": 0.25,
    "turnover_rate": 0.25,
    "market_cap": 0.20,
    "limit_up_strength": 0.10,
}

GAIN_MIN = 3.0
GAIN_MAX = 8.0


def _median(values: Sequence[float]) -> float:
    sorted_vals = sorted(v for v in values if v == v)  # 过滤 NaN
    if not sorted_vals:
        return 0.0
    n = len(sorted_vals)
    mid = n // 2
    if n % 2 == 1:
        return sorted_vals[mid]
    return (sorted_vals[mid - 1] + sorted_vals[mid]) / 2.0


class ScoreCalculator:
    """综合得分计算器，基于全样本分布对单条记录打分。"""

    def __init__(self, results: List[dict], strategy: str):
        self.strategy = strategy
        self.results = results
        self._prepare_medians()

    def _prepare_medians(self) -> None:
        gains = [r.get("gain") for r in self.results if r.get("gain") is not None]
        vrs = [r.get("volume_ratio") for r in self.results if r.get("volume_ratio") is not None]
        trs = [r.get("turnover_rate") for r in self.results if r.get("turnover_rate") is not None]
        caps = [r.get("market_cap") for r in self.results if r.get("market_cap") is not None]
        self.median_gain = _median(gains) if gains else GAIN_MIN
        self.median_vr = _median(vrs) if vrs else 2.0
        self.median_tr = _median(trs) if trs else 2.0
        self.median_cap = _median(caps) if caps else 100.0

    def _gain_score(self, row: dict) -> float:
        gain = row.get("gain")
        if gain is None or gain != gain:
            gain = self.median_gain
        norm = (gain - GAIN_MIN) / (GAIN_MAX - GAIN_MIN) if GAIN_MAX > GAIN_MIN else 0.5
        return max(0.0, min(1.0, norm))

    def _volume_score(self, row: dict) -> float:
        vr = row.get("volume_ratio")
        if vr is None or vr != vr:
            vr = self.median_vr
        return max(0.0, min(1.0, (vr - 1.0) / 9.0))  # 量比 1~10 映射 0~1

    def _turnover_score(self, row: dict) -> float:
        tr = row.get("turnover_rate")
        if tr is None or tr != tr:
            tr = self.median_tr
        return max(0.0, min(1.0, tr / 15.0))  # 换手 0~15% 映射 0~1

    def _cap_score(self, row: dict) -> float:
        cap = row.get("market_cap")
        if cap is None or cap != cap:
            cap = self.median_cap
        return max(0.0, min(1.0, 1.0 - cap / 200.0))  # 市值越小得分越高

    def _limit_up_strength(self, row: dict) -> float:
        if self.strategy != "A":
            return 0.5  # 条件 B 中性分
        dates = row.get("limit_up_dates", "")
        if not dates:
            return 0.0
        count = str(dates).count(",") + 1 if str(dates).strip() else 0
        return max(0.0, min(1.0, count / 5.0))

    def score_stock(self, row: dict) -> dict:
        dims = {
            "gain": self._gain_score(row),
            "volume_ratio": self._volume_score(row),
            "turnover_rate": self._turnover_score(row),
            "market_cap": self._cap_score(row),
            "limit_up_strength": self._limit_up_strength(row),
        }
        total = sum(dims[k] * WEIGHTS[k] for k in WEIGHTS)
        return {"score": round(total * 100, 2), "score_breakdown": dims}


def rank_results(results: List[dict], top_n: Optional[int] = None) -> List[dict]:
    """按综合得分降序排列，可截取 Top N。

    原地写入每条的 score 字段，返回排序后的新列表。
    """
    if not results:
        return []
    strategy = results[0].get("strategy", "A")
    calculator = ScoreCalculator(results, strategy)
    ranked = []
    for r in results:
        enriched = dict(r)
        scored = calculator.score_stock(r)
        enriched["score"] = scored["score"]
        enriched["score_breakdown"] = scored["score_breakdown"]
        ranked.append(enriched)
    ranked.sort(key=lambda x: x["score"], reverse=True)
    if top_n is not None and top_n > 0:
        ranked = ranked[:top_n]
    return ranked
