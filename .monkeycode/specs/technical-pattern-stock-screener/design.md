# 技术形态选股工具

Feature Name: technical-pattern-stock-screener
Updated: 2026-08-12

## Description

本工具是一个基于技术面形态的 A 股选股筛选器，采用 Python 编写、akshare 作为行情数据源，以命令行脚本方式手动运行。系统从沪深主板股票池中，依据四项形态条件（当日涨幅、上影线比率、下影线比率、实体比率）加涨停背景、量比、换手率、市值及板块排除规则，筛选出目标股票，并输出控制台结果与 CSV 文件。

## Architecture

```mermaid
graph TD
    A["用户执行 CLI 命令"] --> B["主程序 scheduler.py"]
    B --> C["数据获取模块 datasource"]
    C --> D["akshare 数据源"]
    C --> E["数据缓存 cache"]
    B --> F["条件筛选模块 screener"]
    F --> G["形态条件计算"]
    F --> H["涨停背景判断"]
    F --> I["板块/ST/市值排除"]
    B --> J["结果输出模块 output"]
    J --> K["控制台表格输出"]
    J --> L["CSV 文件输出"]
```

### 架构说明

- **主程序**：负责编排整个筛选流程，读取命令行参数、调用各模块、汇总结果。
- **数据获取模块**：封装 akshare 接口，提供股票列表、日线行情、市值等数据获取能力，并做本地缓存以减少重复请求。
- **条件筛选模块**：实现全部选股规则的纯函数计算，与数据源解耦，便于单测。
- **结果输出模块**：将筛选结果格式化为控制台表格并写入 CSV。

## Components and Interfaces

### 1. 主程序 `screener.py`

- 解析命令行参数（`--output-dir`、`--limit` 等）
- 编排数据获取 → 筛选 → 输出流程
- 打印进度信息
- 出错时输出错误信息并以非零退出码退出

### 2. 数据获取模块 `datasource.py`

| 方法 | 说明 |
|------|------|
| `get_stock_list()` | 获取沪深主板股票列表（代码、名称），过滤 ST 与主板外代码 |
| `get_daily_history(symbol, days)` | 获取单只股票最近 N 个交易日日线数据 |
| `get_market_cap(symbol)` | 获取股票最新总市值 |
| `get_realtime_quote()` | 获取全市场实时行情快照（量比、换手率、最新价、涨跌幅、总市值） |

### 3. 条件筛选模块 `screener_logic.py`

纯函数集合，输入单只股票的行情数据（DataFrame），输出是否满足条件：

| 函数 | 规则 |
|------|------|
| `check_gain(df)` | `3% ≤ (close - prev_close) / prev_close ≤ 8%` |
| `check_upper_shadow(df)` | `(high - close) / close > 1%` |
| `check_lower_shadow(df)` | `(open - low) / close > 1%` |
| `check_body_ratio(df)` | `abs(close - open) / close < 0.5%` |
| `check_limit_up(df)` | 最近 20 个交易日内存在收盘涨幅达到涨停幅度 |
| `check_volume_ratio(row)` | 实时量比 `≥ 2` |
| `check_turnover(row)` | 实时换手率 `≥ 2%` |
| `check_market_cap(row)` | 总市值 `< 200` 亿元 |

### 4. 结果输出模块 `output.py`

- `print_results(results)`：以对齐表格打印控制台结果
- `save_csv(results, output_dir)`：写入带日期命名的 CSV 文件

## Data Models

### 股票基本信息

| 字段 | 类型 | 说明 |
|------|------|------|
| `symbol` | string | 股票代码（如 600000） |
| `name` | string | 股票名称 |
| `board` | string | 所属板块 |

### 日线行情（单只股票）

| 字段 | 类型 | 说明 |
|------|------|------|
| `date` | date | 交易日期 |
| `open` | float | 开盘价 |
| `high` | float | 最高价 |
| `low` | float | 最低价 |
| `close` | float | 收盘价 |
| `pct_change` | float | 涨跌幅 |

### 筛选结果记录

| 字段 | 说明 |
|------|------|
| `symbol` / `name` | 股票代码 / 名称 |
| `price` | 最新收盘价 |
| `gain` | 当日涨幅（百分比） |
| `market_cap` | 总市值（亿元） |
| `upper_shadow_ratio` | 上影线比率（百分比） |
| `lower_shadow_ratio` | 下影线比率（百分比） |
| `body_ratio` | 实体比率（百分比） |
| `volume_ratio` | 量比 |
| `turnover_rate` | 换手率（百分比） |
| `limit_up_dates` | 近 20 日内涨停日期列表 |

## Correctness Properties

1. 所有比率计算分母为收盘价，收盘价为 0 时该记录不参与筛选并跳过。
2. 涨幅计算以自然日相邻交易日为准，缺失前收盘价（如首日上市）的记录跳过。
3. 市值阈值 200 亿元为硬边界，总市值恰好等于 200 亿的股票被排除。
4. 形态四项条件（涨幅、上影线、下影线、实体）必须全部满足（AND 关系）。
5. 活跃度条件（量比 ≥ 2、换手率 ≥ 2%）基于实时行情快照判定，与形态条件同为 AND 关系。
6. 股票池仅包含沪深主板，最终结果不得包含创业板、科创板、北交所或 ST 股票。
7. 涨停判断在最近 20 个交易日窗口内进行，以收盘价达到涨停幅度为判定标准。
8. 实时快照缺失量比或换手率字段的股票直接排除。

## Error Handling

| 错误场景 | 处理策略 |
|----------|----------|
| akshare 网络请求失败/超时 | 记录错误，跳过该股票，继续处理其余股票；若全量失败则报错退出 |
| 个股历史数据为空 | 跳过该股票 |
| 实时快照缺少量比/换手率字段 | 排除该股票并记录原因 |
| 输出目录不存在 | 自动创建该目录 |
| CSV 写入失败 | 报错并退出，返回非零退出码 |
| 涨停幅度未知（如新股） | 以 10% 作为主板默认涨停幅度，名称含 ST 的已排除 |

## Test Strategy

- **单元测试**：使用 pytest 覆盖 `screener_logic.py` 中各条件函数，构造包含已知数值的模拟行情 DataFrame，验证边界值（3%、8%、1%、0.5%、量比 2、换手率 2%、200 亿）。
- **组合测试**：验证 AND 组合逻辑，构造部分满足条件的用例确认被正确排除。
- **排除规则测试**：验证创业板代码、ST 名称、市值超限的股票均被排除。
- **集成测试（可选）**：使用固定日期的模拟数据运行完整流程，验证 CSV 输出格式与字段完整性。
- **手动验证**：用户运行真实命令，人工核对筛选结果与行情数据一致性。

## References

[^1]: (https://akshare.akfamily.xyz/) - akshare 官方文档，A 股行情与市值数据接口参考
