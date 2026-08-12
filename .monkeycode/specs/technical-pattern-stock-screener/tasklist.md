# Task List: 技术形态选股工具

Feature Name: technical-pattern-stock-screener

## 1. 项目初始化

- [x] 1.1 初始化 Python 项目结构（pyproject.toml、包目录、requirements）
- [x] 1.2 安装依赖 akshare、pandas、pytest

## 2. 数据获取模块 datasource

- [x] 2.1 实现 `get_stock_list()` 获取沪深主板股票列表，过滤 ST 与主板外代码
- [x] 2.2 实现 `get_daily_history(symbol, days)` 获取个股日线数据
- [x] 2.3 实现 `get_realtime_quote()` 获取全市场实时快照（量比、换手率、市值）
- [x] 2.4 实现数据缓存以减少重复请求

## 3. 共享筛选逻辑 screener_logic

- [x] 3.1 实现形态条件 `check_gain` / `check_upper_shadow` / `check_lower_shadow` / `check_body_ratio`
- [x] 3.2 实现排除规则 `check_market_cap`、板块/ST 过滤
- [x] 3.3 编写共享筛选逻辑单元测试

## 4. 策略编排 strategies

- [x] 4.1 实现条件 A：形态 + 近 20 日涨停背景 + 排除规则
- [x] 4.2 实现条件 B：形态 + 量比 ≥ 2 且换手率 ≥ 2% + 排除规则
- [x] 4.3 编写策略编排单元测试

## 5. 结果输出 output

- [x] 5.1 实现控制台表格输出 `print_results`
- [x] 5.2 实现 CSV 输出 `save_csv`（含策略标识与日期命名）
- [x] 5.3 编写输出模块单元测试

## 6. 主程序与集成

- [x] 6.1 实现 CLI 主程序 `screener.py`（参数解析、编排流程、进度与错误处理）
- [x] 6.2 编写集成测试验证两套策略独立输出
- [x] 6.3 全量运行测试并完成手动冒烟验证
