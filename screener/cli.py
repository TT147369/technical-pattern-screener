"""技术形态选股工具 CLI 主程序。

用法：
    python -m screener.cli [--output-dir DIR] [--limit N]

分别运行条件 A 与条件 B 两套独立策略，输出控制台表格与 CSV 文件。
"""

from __future__ import annotations

import argparse
import sys
import time
from typing import List, Optional

import pandas as pd

from screener import datasource, output, strategies

EXIT_OK = 0
EXIT_FAILURE = 1


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="screener",
        description="基于技术面形态的 A 股选股筛选器（条件 A / 条件 B）",
    )
    parser.add_argument(
        "--output-dir",
        default=".",
        help="CSV 输出目录（默认当前目录）",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="最多筛选股票数（用于调试，默认全部沪深主板）",
    )
    return parser.parse_args(argv)


def _progress(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def run(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)

    try:
        _progress("正在获取沪深主板股票列表...")
        stock_list = datasource.get_stock_list()
        symbols = stock_list["symbol"].tolist()
        if args.limit:
            symbols = symbols[: args.limit]
        _progress(f"股票池共 {len(symbols)} 只")

        _progress("正在获取实时行情快照...")
        quote = datasource.get_realtime_quote(symbols)
        quote = quote.set_index("symbol")
        _progress(f"实时行情 {len(quote)} 条")

        results_a: List[dict] = []
        results_b: List[dict] = []
        errors = 0

        total = len(symbols)
        for idx, symbol in enumerate(symbols, 1):
            try:
                if symbol not in quote.index:
                    continue
                row = dict(quote.loc[symbol])
                row["symbol"] = symbol

                if not strategies.prefilter(row):
                    continue

                result_b = strategies.run_strategy_b(row)
                if result_b:
                    results_b.append(result_b)

                history: Optional[pd.DataFrame] = datasource.get_daily_history(symbol, 20)
                result_a = strategies.run_strategy_a(row, history)
                if result_a:
                    results_a.append(result_a)
            except Exception:  # noqa: BLE001
                errors += 1
                continue

            if idx % 100 == 0 or idx == total:
                _progress(f"进度 {idx}/{total}，条件A命中 {len(results_a)}，条件B命中 {len(results_b)}")

        output.print_results(strategies.STRATEGY_A, results_a)
        output.print_results(strategies.STRATEGY_B, results_b)

        if results_a or results_b:
            path_a = output.save_csv(strategies.STRATEGY_A, results_a, args.output_dir)
            path_b = output.save_csv(strategies.STRATEGY_B, results_b, args.output_dir)
            _progress(f"CSV 已保存: {path_a}")
            _progress(f"CSV 已保存: {path_b}")
        else:
            _progress("两套条件均无符合条件的股票，未生成 CSV 文件")

        if errors:
            _progress(f"处理中跳过 {errors} 只出错股票")
        return EXIT_OK
    except Exception as exc:  # noqa: BLE001
        print(f"运行失败: {exc}", file=sys.stderr)
        return EXIT_FAILURE


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
