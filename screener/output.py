"""结果输出模块：控制台表格与 CSV 文件输出。"""

from __future__ import annotations

import csv
import os
from datetime import datetime
from typing import List

STRATEGY_COLUMNS = {
    "A": [
        "strategy",
        "symbol",
        "name",
        "score",
        "price",
        "gain",
        "market_cap",
        "upper_shadow_ratio",
        "lower_shadow_ratio",
        "body_ratio",
        "limit_up_dates",
        "pe",
        "roe",
        "profit_growth",
    ],
    "B": [
        "strategy",
        "symbol",
        "name",
        "score",
        "price",
        "gain",
        "market_cap",
        "upper_shadow_ratio",
        "lower_shadow_ratio",
        "body_ratio",
        "volume_ratio",
        "turnover_rate",
        "pe",
        "roe",
        "profit_growth",
    ],
}

COLUMN_LABELS = {
    "strategy": "策略",
    "symbol": "代码",
    "name": "名称",
    "score": "得分",
    "price": "最新价",
    "gain": "涨幅%",
    "market_cap": "市值(亿)",
    "upper_shadow_ratio": "上影线%",
    "lower_shadow_ratio": "下影线%",
    "body_ratio": "实体%",
    "volume_ratio": "量比",
    "turnover_rate": "换手率%",
    "limit_up_dates": "近20日涨停日期",
    "pe": "PE",
    "roe": "ROE%",
    "profit_growth": "净利增速%",
}


def _format_row(row: dict, columns: List[str]) -> List[str]:
    values = []
    for col in columns:
        value = row.get(col, "")
        if col in (
            "price",
            "market_cap",
            "upper_shadow_ratio",
            "lower_shadow_ratio",
            "body_ratio",
            "volume_ratio",
            "turnover_rate",
            "pe",
            "roe",
            "profit_growth",
        ):
            value = "" if value in (None, "") else f"{float(value):.2f}"
        elif col in ("gain", "score"):
            value = "" if value in (None, "") else f"{float(value):.2f}"
        values.append(str(value))
    return values


def print_results(strategy: str, results: List[dict]) -> None:
    """以对齐表格打印某套策略的控制台结果。"""
    columns = STRATEGY_COLUMNS[strategy]
    headers = [COLUMN_LABELS[col] for col in columns]
    rows = [_format_row(r, columns) for r in results]

    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def render_line(cells):
        return " | ".join(cell.ljust(widths[i]) for i, cell in enumerate(cells))

    title = f"=== 条件{strategy}选股结果（共 {len(results)} 只）==="
    print(title)
    if not results:
        print("无符合条件的股票")
        print()
        return
    print(render_line(headers))
    print("-+-".join("-" * w for w in widths))
    for row in rows:
        print(render_line(row))
    print()


def save_csv(strategy: str, results: List[dict], output_dir: str = ".") -> str:
    """将某套策略结果写入 CSV，文件名含策略标识与运行日期。

    返回生成的 CSV 文件路径。
    """
    os.makedirs(output_dir, exist_ok=True)
    date_str = datetime.now().strftime("%Y%m%d")
    path = os.path.join(output_dir, f"screener_strategy_{strategy}_{date_str}.csv")
    columns = STRATEGY_COLUMNS[strategy]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow([COLUMN_LABELS[col] for col in columns])
        for r in results:
            writer.writerow(_format_row(r, columns))
    return path
