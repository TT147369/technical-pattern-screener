"""数据源缓存测试：验证 TTL 缓存过期后重新获取数据。"""

import threading
import time

import pytest

from screener import datasource


class TestTtlCache:
    def test_cache_returns_same_within_ttl(self):
        calls = {"count": 0}

        @datasource.ttl_cache(seconds=60)
        def fetch():
            calls["count"] += 1
            return calls["count"]

        first = fetch()
        second = fetch()
        assert first == second == 1
        assert calls["count"] == 1

    def test_cache_refetches_after_expiry(self):
        calls = {"count": 0}

        @datasource.ttl_cache(seconds=0.05)
        def fetch():
            calls["count"] += 1
            return calls["count"]

        first = fetch()
        time.sleep(0.1)
        second = fetch()
        assert first == 1
        assert second == 2
        assert calls["count"] == 2

    def test_cache_keyed_by_args(self):
        calls = {"count": 0}

        @datasource.ttl_cache(seconds=60)
        def fetch(key):
            calls["count"] += 1
            return f"{key}-{calls['count']}"

        assert fetch("a") == "a-1"
        assert fetch("a") == "a-1"
        assert fetch("b") == "b-2"

    def test_thread_safety(self):
        calls = {"count": 0}
        results = []

        @datasource.ttl_cache(seconds=60)
        def fetch():
            calls["count"] += 1
            return calls["count"]

        threads = [threading.Thread(target=lambda: results.append(fetch())) for _ in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        # 结果一致（可能同一时刻多线程同时触发，但值不冲突）
        assert all(r == results[0] for r in results)


class TestConstants:
    def test_kline_cache_ttl_short(self):
        # 日K盘中实时变化，过期时间应较短以支持动态更新
        assert datasource.KLINE_CACHE_TTL <= 120

    def test_stock_list_cache_ttl_long(self):
        # 股票列表变动极慢，过期时间可较长
        assert datasource.STOCK_LIST_CACHE_TTL >= 600
