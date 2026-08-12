"""基本面模块：获取并过滤财务指标。

数据源：
- PE / PB：腾讯实时行情快照中已包含（datasource 提供）
- ROE、净利润增长率：新浪财务指标页面解析
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Dict, Optional

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

SINA_HEADERS = {
    "Referer": "https://finance.sina.com.cn",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}
REQUEST_TIMEOUT = 15
MAX_RETRY = 3

# 新浪财务指标接口 URL 模板，ctrl 为报告期年份
SINA_FIN_URL = (
    "https://money.finance.sina.com.cn/corp/go.php/"
    "vFD_FinancialGuideLine/stockid/{symbol}/ctrl/{year}/displaytype/4.phtml"
)


def _tencent_market_symbol(symbol: str) -> str:
    if symbol.startswith(("600", "601", "603", "605", "688", "689")):
        return f"sh{symbol}"
    return f"sz{symbol}"


def _to_float(value: str) -> Optional[float]:
    value = value.strip().replace("%", "").replace("--", "")
    if not value:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@lru_cache(maxsize=64)
def get_financial_indicators(symbol: str) -> Dict[str, Optional[float]]:
    """获取股票最新报告期的 ROE 与净利润增长率（%）。

    解析新浪财务指标页面中第一列（最新报告期）数值。请求失败时返回空字典。
    """
    market_symbol = _tencent_market_symbol(symbol)
    digits = market_symbol[-6:]
    year = "2025"  # 最新完整报告期；后续可扩展为动态年份
    url = SINA_FIN_URL.format(symbol=digits, year=year)

    last_exc: Optional[Exception] = None
    for _ in range(MAX_RETRY):
        try:
            resp = requests.get(url, headers=SINA_HEADERS, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            resp.encoding = "gbk"
            return _parse_financial_page(resp.text)
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
    logger.warning("获取 %s 财务指标失败: %s", symbol, last_exc)
    return {}


def _parse_financial_page(html: str) -> Dict[str, Optional[float]]:
    """从财务指标页面提取净资产收益率与净利润增长率。"""
    soup = BeautifulSoup(html, "lxml")
    result: Dict[str, Optional[float]] = {"roe": None, "profit_growth": None}
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        for row in rows:
            cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
            if not cells:
                continue
            label = cells[0]
            value = cells[1] if len(cells) > 1 else ""
            if "净资产收益率" in label and "加权" not in label:
                result["roe"] = _to_float(value)
            elif "净利润增长率" in label:
                result["profit_growth"] = _to_float(value)
    return result


def filter_by_fundamental(
    results: list,
    min_roe: Optional[float] = None,
    min_profit_growth: Optional[float] = None,
    max_pe: Optional[float] = None,
) -> list:
    """按基本面阈值过滤结果列表。

    数据缺失或不可用的股票跳过该指标判定（不排除）。返回过滤后的新列表，
    并在每条结果中补充 pe / roe / profit_growth 字段。
    """
    filtered = []
    for r in results:
        pe = _pe_from_row(r)
        indicators = get_financial_indicators(r["symbol"])
        r["pe"] = pe
        r["roe"] = indicators.get("roe")
        r["profit_growth"] = indicators.get("profit_growth")

        if min_roe is not None and r["roe"] is not None and r["roe"] < min_roe:
            continue
        if (
            min_profit_growth is not None
            and r["profit_growth"] is not None
            and r["profit_growth"] < min_profit_growth
        ):
            continue
        if max_pe is not None and pe is not None and pe <= 0:
            continue
        if max_pe is not None and pe is not None and pe > max_pe:
            continue
        filtered.append(r)
    return filtered


def _pe_from_row(row: dict) -> Optional[float]:
    pe = row.get("pe")
    if pe is None:
        pe = row.get("dynamic_pe")
    if pe is None:
        return None
    try:
        return float(pe)
    except (TypeError, ValueError):
        return None
