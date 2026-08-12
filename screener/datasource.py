"""数据获取模块：封装新浪与腾讯行情数据源。

数据源说明：
- 股票列表：新浪财经 Market_Center 接口（分页获取沪深 A 股全量）
- 实时行情：腾讯行情 qt.gtimg.cn（批量查询，含量比、换手率、总市值）
- 历史K线：腾讯 fqkline 接口（前复权日K，用于涨停背景判断）
"""

from __future__ import annotations

import functools
import threading
import time
from typing import List, Optional

import pandas as pd
import requests

MAIN_BOARD_PREFIXES = ("600", "601", "603", "605", "000", "001", "002", "003")
SINA_UA = {
    "Referer": "https://finance.sina.com.cn",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}
REQUEST_TIMEOUT = 15
MAX_RETRY = 3

# 数据缓存有效期（秒）。日K在盘中实时变化，需短过期保证动态更新；
# 股票列表变动极慢，可长过期。
KLINE_CACHE_TTL = 60
STOCK_LIST_CACHE_TTL = 1800


def ttl_cache(seconds: int):
    """带过期时间的线程安全缓存装饰器。

    与 lru_cache 的区别：缓存项超过 seconds 秒后自动失效并重新获取，
    用于确保盘中行情动态更新。
    """

    def decorator(func):
        cache: dict = {}
        cache_lock = threading.Lock()

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            key = args + tuple(sorted(kwargs.items()))
            now = time.time()
            with cache_lock:
                hit = cache.get(key)
                if hit and now - hit[0] < seconds:
                    return hit[1]
            value = func(*args, **kwargs)
            with cache_lock:
                cache[key] = (now, value)
            return value

        return wrapper

    return decorator


def _safe_request(url: str, params: Optional[dict] = None, headers=None) -> requests.Response:
    """带重试的 HTTP 请求。"""
    last_exc: Optional[Exception] = None
    for _ in range(MAX_RETRY):
        try:
            resp = requests.get(url, params=params, headers=headers or {}, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            return resp
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            time.sleep(1)
    raise RuntimeError(f"请求失败 {url}: {last_exc}")


def _is_main_board(symbol: str) -> bool:
    """判断股票代码是否属于沪深主板。"""
    return symbol.startswith(MAIN_BOARD_PREFIXES)


def _is_st(name: str) -> bool:
    """判断股票名称是否为 ST / *ST。"""
    return "ST" in name.upper()


@ttl_cache(STOCK_LIST_CACHE_TTL)
def get_stock_list() -> pd.DataFrame:
    """获取沪深主板股票列表（代码、名称），过滤 ST 与主板外代码。

    新浪 hs_a 节点返回沪深京全部 A 股，分页拉取后按主板前缀过滤。
    """
    records: List[dict] = []
    page = 1
    while True:
        params = {
            "page": page,
            "num": "100",
            "sort": "symbol",
            "asc": "1",
            "node": "hs_a",
        }
        resp = _safe_request(
            "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
            "Market_Center.getHQNodeData",
            params=params,
            headers=SINA_UA,
        )
        data = resp.json()
        if not data:
            break
        for item in data:
            records.append({"symbol": item["code"], "name": item["name"]})
        page += 1
        if len(data) < 100:
            break
    df = pd.DataFrame(records)
    df = df[df["symbol"].apply(_is_main_board)]
    df = df[~df["name"].apply(_is_st)]
    return df.reset_index(drop=True)


def _tencent_symbol(symbol: str) -> str:
    """将 6 位代码转换为腾讯行情符号（如 600000 -> sh600000）。"""
    if symbol.startswith(("600", "601", "603", "605", "688", "689")):
        return f"sh{symbol}"
    if symbol.startswith(("000", "001", "002", "003", "300", "301")):
        return f"sz{symbol}"
    raise ValueError(f"无法识别板块的股票代码: {symbol}")


def _parse_tencent_quote(raw: str) -> dict:
    """解析腾讯行情单条数据（~ 分隔字段）。"""
    fields = raw.split("~")
    if len(fields) < 50 or fields[1] == "":
        return {}
    return {
        "symbol": fields[2],
        "name": fields[1],
        "price": _to_float(fields[3]),
        "pre_close": _to_float(fields[4]),
        "open": _to_float(fields[5]),
        "high": _to_float(fields[33]),
        "low": _to_float(fields[34]),
        "close": _to_float(fields[3]),  # 收盘价：收盘后即最新价，与 price 一致
        "pct_change": _to_float(fields[32]),
        "volume_ratio": _to_float(fields[49]),
        "turnover_rate": _to_float(fields[38]),
        "total_mv": _to_float(fields[45]),  # 总市值（亿元）
        "float_mv": _to_float(fields[44]),  # 流通市值（亿元）
        "dynamic_pe": _to_float(fields[39]),  # 动态市盈率
        "pb": _to_float(fields[46]),  # 市净率
    }


def _to_float(value: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def get_realtime_quote(symbols: Optional[List[str]] = None) -> pd.DataFrame:
    """获取实时行情快照。

    腾讯批量行情接口一次最多查询 60 只股票，返回字段含量比、换手率、
    涨跌幅、今开昨收最高最低、总市值（亿元）。
    """
    df_list = get_stock_list()
    if symbols is None:
        symbols = df_list["symbol"].tolist()
    # 兼容传入 DataFrame 或其他可迭代类型
    symbols = [str(s) for s in symbols]

    all_records: List[dict] = []
    batch_size = 60
    for i in range(0, len(symbols), batch_size):
        batch = symbols[i : i + batch_size]
        q = ",".join(_tencent_symbol(s) for s in batch)
        resp = _safe_request("https://qt.gtimg.cn/q=" + q)
        resp.encoding = "gbk"
        for line in resp.text.splitlines():
            if "=" not in line:
                continue
            payload = line.split("=", 1)[1].strip().strip(';"')
            record = _parse_tencent_quote(payload)
            if record:
                all_records.append(record)
        time.sleep(0.1)

    if not all_records:
        raise RuntimeError("实时行情快照为空")
    return pd.DataFrame(all_records)


@ttl_cache(KLINE_CACHE_TTL)
def get_daily_history(symbol: str, days: int = 20) -> Optional[pd.DataFrame]:
    """获取单只股票最近 N 个交易日的日K线（前复权）。"""
    tsymbol = _tencent_symbol(symbol)
    url = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
    params = {"param": f"{tsymbol},day,,,{days},qfq"}
    resp = _safe_request(url, params=params)
    data = resp.json()
    try:
        node = data["data"][tsymbol]
        klines = node.get("qfqday") or node.get("day")
    except (KeyError, TypeError):
        return None
    if not klines:
        return None
    records = [
        {
            "date": k[0],
            "open": float(k[1]),
            "close": float(k[2]),
            "high": float(k[3]),
            "low": float(k[4]),
            "volume": float(k[5]) if len(k) >= 6 else float("nan"),  # 成交量（手）
        }
        for k in klines
        if len(k) >= 5
    ]
    if not records:
        return None
    df = pd.DataFrame(records)
    df["pct_change"] = df["close"].pct_change() * 100
    return df.tail(days).reset_index(drop=True)
