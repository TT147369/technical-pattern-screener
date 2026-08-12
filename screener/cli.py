"""技术形态选股工具 CLI 主程序。

用法：
    python -m screener.cli [--output-dir DIR] [--limit N] [--top-n N]

分别运行条件 A 与条件 B 两套独立策略，按综合得分排序，输出控制台表格与 CSV 文件。
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from typing import List, Optional

import pandas as pd

from screener import backtest, datasource, fundamental, output, scoring, strategies

EXIT_OK = 0
EXIT_FAILURE = 1


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="screener",
        description="基于技术面形态的 A 股选股筛选器（条件 A / 条件 B）",
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    screen_parser = subparsers.add_parser("screen", help="运行选股筛选")
    screen_parser.add_argument(
        "--output-dir",
        default=".",
        help="CSV 输出目录（默认当前目录）",
    )
    screen_parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="最多筛选股票数（用于调试，默认全部沪深主板）",
    )
    screen_parser.add_argument(
        "--top-n",
        type=int,
        default=None,
        help="按综合得分输出排名前 N 只（默认全部命中）",
    )
    screen_parser.add_argument(
        "--min-roe",
        type=float,
        default=None,
        help="基本面过滤：ROE 下限（%），不设则不过滤",
    )
    screen_parser.add_argument(
        "--min-profit-growth",
        type=float,
        default=None,
        help="基本面过滤：净利润增长率下限（%），不设则不过滤",
    )
    screen_parser.add_argument(
        "--max-pe",
        type=float,
        default=None,
        help="基本面过滤：市盈率上限，不设则不过滤",
    )

    backtest_parser = subparsers.add_parser("backtest", help="运行策略回测")
    backtest_parser.add_argument(
        "--hold-days",
        type=int,
        default=5,
        help="持有期（交易日），默认 5",
    )
    backtest_parser.add_argument(
        "--sample",
        type=int,
        default=None,
        help="回测股票样本数（默认全部沪深主板，耗时长）",
    )
    backtest_parser.add_argument(
        "--start-date",
        default="",
        help="回测起始日期 YYYYMMDD（默认近一年）",
    )
    backtest_parser.add_argument(
        "--end-date",
        default="",
        help="回测结束日期 YYYYMMDD（默认当前）",
    )

    args = parser.parse_args(argv)
    if args.command is None:
        args.command = "screen"
    return args


def _progress(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def _run_screen(args) -> int:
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

    results_a = scoring.rank_results(results_a, args.top_n)
    results_b = scoring.rank_results(results_b, args.top_n)

    if any(v is not None for v in (args.min_roe, args.min_profit_growth, args.max_pe)):
        _progress("正在进行基本面过滤...")
        results_a = fundamental.filter_by_fundamental(
            results_a, min_roe=args.min_roe, min_profit_growth=args.min_profit_growth, max_pe=args.max_pe
        )
        results_b = fundamental.filter_by_fundamental(
            results_b, min_roe=args.min_roe, min_profit_growth=args.min_profit_growth, max_pe=args.max_pe
        )
        _progress(
            f"基本面过滤后：条件A {len(results_a)} 只，条件B {len(results_b)} 只"
        )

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


def _run_backtest(args) -> int:
    logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(message)s", datefmt="%H:%M:%S")
    _progress("开始策略回测，请稍候（逐股票拉取历史K线）...")
    results = backtest.run_backtest_all(
        start_date=args.start_date,
        end_date=args.end_date,
        hold_days=args.hold_days,
        sample=args.sample,
    )
    for strategy in ("A", "B"):
        r = results[strategy]
        print()
        print(f"=== 条件{strategy}回测结果（持有 {args.hold_days} 日）===")
        print(f"交易次数: {r['trade_count']}")
        print(f"平均收益: {r['avg_return']}%")
        print(f"胜率: {r['win_rate']}%")
        if r["profit_loss_ratio"] is not None:
            print(f"盈亏比: {r['profit_loss_ratio']}")
        else:
            print("盈亏比: 无亏损样本")
        monthly = r.get("monthly_returns", {})
        if monthly:
            print("月度收益分布:")
            for month, ret in sorted(monthly.items()):
                print(f"  {month}: {ret:.2f}%")
    return EXIT_OK


def run(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)

    try:
        if args.command == "backtest":
            return _run_backtest(args)
        return _run_screen(args)
    except Exception as exc:  # noqa: BLE001
        print(f"运行失败: {exc}", file=sys.stderr)
        return EXIT_FAILURE


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
