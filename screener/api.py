"""Web 应用版后端：基于 Python 标准库 http.server 提供选股与回测接口。

用法：
    python -m screener.api [--port PORT] [--host HOST]

端点：
    GET /           返回前端页面
    GET /api/screen 运行两套策略，返回 JSON 结果
    GET /api/backtest 返回两套策略回测摘要

前端页面位于 /workspace/web/index.html，可通过 --web-dir 覆盖。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional

import pandas as pd

from screener import backtest, datasource, fundamental, output, scoring, strategies

EXIT_OK = 0
EXIT_FAILURE = 1

DEFAULT_WEB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")


def run_screen(
    limit: Optional[int] = None,
    top_n: Optional[int] = None,
    min_roe: Optional[float] = None,
    min_profit_growth: Optional[float] = None,
    max_pe: Optional[float] = None,
) -> Dict[str, object]:
    """运行两套策略筛选，返回 JSON 可序列化结果。

    与 CLI 复用同一套筛选/打分/基本面逻辑，避免口径不一致。
    """
    stock_list = datasource.get_stock_list()
    symbols = stock_list["symbol"].tolist()
    if limit:
        symbols = symbols[:limit]

    quote = datasource.get_realtime_quote(symbols)
    quote = quote.set_index("symbol")

    results_a: List[dict] = []
    results_b: List[dict] = []
    errors = 0

    total = len(symbols)
    for symbol in symbols:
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

    results_a = scoring.rank_results(results_a, top_n)
    results_b = scoring.rank_results(results_b, top_n)

    if any(v is not None for v in (min_roe, min_profit_growth, max_pe)):
        results_a = fundamental.filter_by_fundamental(
            results_a, min_roe=min_roe, min_profit_growth=min_profit_growth, max_pe=max_pe
        )
        results_b = fundamental.filter_by_fundamental(
            results_b, min_roe=min_roe, min_profit_growth=min_profit_growth, max_pe=max_pe
        )

    columns = output.STRATEGY_COLUMNS
    return {
        "results": {
            "A": _to_jsonable(results_a, columns["A"]),
            "B": _to_jsonable(results_b, columns["B"]),
        },
        "summary": {
            "total_stocks": total,
            "strategy_a_hits": len(results_a),
            "strategy_b_hits": len(results_b),
            "errors": errors,
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
    }


def run_backtest_summary(
    hold_days: int = 5,
    sample: Optional[int] = None,
    start_date: str = "",
    end_date: str = "",
) -> Dict[str, object]:
    """返回两套策略的回测摘要。"""
    results = backtest.run_backtest_all(
        start_date=start_date,
        end_date=end_date,
        hold_days=hold_days,
        sample=sample,
    )
    return {"results": results}


def _to_jsonable(rows: List[dict], columns: List[str]) -> List[dict]:
    """将结果行转换为仅含指定列且可 JSON 序列化的字典列表。"""
    out: List[dict] = []
    for row in rows:
        item: Dict[str, object] = {}
        for col in columns:
            value = row.get(col)
            if value is None or (isinstance(value, float) and value != value):
                item[col] = None
            elif isinstance(value, list):
                item[col] = value
            elif isinstance(value, (int, float, str, bool)):
                item[col] = value
            else:
                item[col] = str(value)
        out.append(item)
    return out


def _read_static(path: str, web_dir: str) -> bytes:
    """读取 web 目录下的静态文件，路径穿越保护。"""
    root = os.path.abspath(web_dir)
    full = os.path.abspath(os.path.join(root, path.lstrip("/")))
    if not full.startswith(root) or not os.path.isfile(full):
        raise FileNotFoundError(path)
    with open(full, "rb") as fh:
        return fh.read()


_MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
}


class _Handler(BaseHTTPRequestHandler):
    web_dir: str = DEFAULT_WEB_DIR

    def log_message(self, fmt: str, *args) -> None:  # noqa: ANN001
        sys.stderr.write("%s - %s\n" % (self.log_date_time_string(), fmt % args))

    def _send_json(self, payload: Dict[str, object], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _send_static(self, path: str) -> None:
        try:
            body = _read_static(path, self.web_dir)
        except FileNotFoundError:
            self._send_json({"error": "not found"}, status=404)
            return
        ext = os.path.splitext(path)[1]
        content_type = _MIME_TYPES.get(ext, "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _parse_int(self, name: str, default: Optional[int] = None) -> Optional[int]:
        raw = self.path.split("?")[-1]
        for part in raw.split("&"):
            if part.startswith(name + "="):
                try:
                    return int(part.split("=", 1)[1])
                except ValueError:
                    return default
        return default

    def _parse_float(self, name: str, default: Optional[float] = None) -> Optional[float]:
        raw = self.path.split("?")[-1]
        for part in raw.split("&"):
            if part.startswith(name + "="):
                try:
                    return float(part.split("=", 1)[1])
                except ValueError:
                    return default
        return default

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?")[0]
        try:
            if path == "/api/screen":
                payload = run_screen(
                    limit=self._parse_int("limit"),
                    top_n=self._parse_int("top_n"),
                    min_roe=self._parse_float("min_roe"),
                    min_profit_growth=self._parse_float("min_profit_growth"),
                    max_pe=self._parse_float("max_pe"),
                )
                self._send_json(payload)
            elif path == "/api/backtest":
                payload = run_backtest_summary(
                    hold_days=self._parse_int("hold_days", 5) or 5,
                    sample=self._parse_int("sample"),
                )
                self._send_json(payload)
            elif path == "/":
                self._send_static("index.html")
            elif path == "/api/health":
                self._send_json({"status": "ok"})
            else:
                self._send_static(path.lstrip("/"))
        except Exception as exc:  # noqa: BLE001
            self._send_json({"error": str(exc)}, status=500)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="screener-api", description="技术形态选股工具 Web 后端")
    parser.add_argument("--host", default="0.0.0.0", help="监听地址（默认 0.0.0.0）")
    # 免费容器平台（Railway/Render 等）通过 PORT 环境变量注入监听端口
    default_port = int(os.environ.get("PORT", "8000"))
    parser.add_argument("--port", type=int, default=default_port, help="监听端口（默认取 PORT 环境变量，缺省 8000）")
    parser.add_argument("--web-dir", default=DEFAULT_WEB_DIR, help="前端静态文件目录")
    return parser.parse_args(argv)


def run(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    _Handler.web_dir = args.web_dir
    server = ThreadingHTTPServer((args.host, args.port), _Handler)
    print(f"选股工具 Web 服务已启动: http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止", flush=True)
    finally:
        server.server_close()
    return EXIT_OK


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
