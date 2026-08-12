# 选股工具增强功能

Feature Name: screener-enhancement
Updated: 2026-08-12

## Description

在现有技术形态选股工具（CLI，两套独立策略）基础上新增五项能力：打分排序、基本面筛选、策略回测、Web 应用版、小程序代码包。数据源沿用腾讯/新浪（东财接口在当前网络不可用）。

## Architecture

```mermaid
graph TD
    A["CLI screener.py"] --> B["共享筛选模块"]
    A --> C["策略编排 strategies"]
    B --> D["打分排序 scoring"]
    B --> E["基本面过滤 fundamental"]
    C --> F["回测引擎 backtest"]
    A --> G["Web 后端 api.py"]
    G --> H["Web 前端 index.html"]
    G --> I["小程序后端接口(复用)"]
    J["小程序前端"] --> I
```

## Components and Interfaces

### 1. 打分排序模块 `scoring.py`

对命中股票计算综合得分：

| 函数 | 说明 |
|------|------|
| `score_stock(row) -> float` | 依据涨幅、量比、换手率、市值计算综合得分（0-100） |
| `rank_results(results, top_n) -> list` | 按得分降序排列并截取 Top N |

得分规则：涨幅 20%、量比 25%、换手率 25%、市值越小越优 20%、涨停强度 10%（条件 A 特有），各维度归一化后加权求和。缺失指标以中位数替代。

### 2. 基本面模块 `fundamental.py`

| 函数 | 说明 |
|------|------|
| `get_pe_pb(symbol) -> dict` | 从腾讯行情获取 PE、PB（快照中已含） |
| `get_financial_indicators(symbol) -> dict` | 获取 ROE、净利润增速（新浪财务接口） |
| `filter_by_fundamental(results, cfg) -> list` | 按阈值过滤，缺失跳过该指标判定 |

### 3. 回测引擎 `backtest.py`

| 函数 | 说明 |
|------|------|
| `run_backtest(strategy, start, end, hold_days) -> BacktestResult` | 逐交易日回测指定策略 |
| `run_backtest_all(start, end) -> dict` | 分别回测条件 A 与条件 B |
| 结果结构 | 交易次数、平均收益、胜率、盈亏比、按月的收益分布 |

实现方式：对每个交易日 t，用当日快照形态判断命中，命中后取 t+hold_days 的收盘价计算收益。为控制请求量，用腾讯日 K 数据批量获取样本股票序列，在内存中逐日评估。

### 4. Web 后端 `api.py`

基于 Python 标准库 `http.server`（无额外依赖）或 Flask（若可用）提供：

| 端点 | 说明 |
|------|------|
| `GET /api/screen` | 运行两套策略，返回 JSON 结果 |
| `GET /api/backtest` | 返回两套策略回测摘要 |
| `GET /` | 返回静态前端页面 |

### 5. Web 前端 `web/index.html`

轻量单页（原生 JS，无构建步骤）：策略切换 Tab、结果表格、得分排序、回测摘要展示。经反向代理/同一端口访问后端。

### 6. 小程序代码包 `miniprogram/`

微信小程序工程：`pages/result/`（结果列表）、`pages/detail/`（个股详情）、`utils/request.js`（接口封装）、`app.js`（后端地址配置）、`README.md`（部署发布说明）。

## Data Models

### 综合得分

| 字段 | 说明 |
|------|------|
| `score` | 综合得分 0-100 |
| `score_breakdown` | 各维度得分（涨幅/量比/换手率/市值/涨停） |

### 回测结果

| 字段 | 说明 |
|------|------|
| `strategy` | 策略标识 A/B |
| `trade_count` | 命中交易次数 |
| `avg_return` | 平均持有期收益（%） |
| `win_rate` | 胜率（%） |
| `profit_loss_ratio` | 盈亏比 |
| `monthly_returns` | 月度收益分布 |

### 基本面指标

| 字段 | 说明 |
|------|------|
| `pe` / `pb` | 市盈率 / 市净率 |
| `roe` | 净资产收益率（%） |
| `profit_growth` | 净利润同比增速（%） |

## Correctness Properties

1. 打分维度缺失时以中位数替代，不中断排序流程。
2. 基本面过滤为可选项，默认关闭；开启时缺失数据跳过该指标而非全量排除。
3. 回测使用前复权价格计算持有期收益，避免除权导致收益失真。
4. 回测持有期收益以上一交易日收盘价为基准计算。
5. Web 后端与 CLI 复用同一筛选逻辑，避免双份实现导致口径不一致。
6. 小程序仅做展示层，计算逻辑全部位于后端，不在前端重复实现筛选规则。

## Error Handling

| 错误场景 | 处理策略 |
|----------|----------|
| 财务接口请求失败 | 该股票基本面标记缺失，跳过判定并记录 |
| 回测某日无数据 | 跳过该日，不影响整体统计 |
| Web 后端端口占用 | 提示更换端口参数 |
| 小程序后端不可达 | 前端显示网络错误提示，不崩溃 |
| 打分字段全缺失 | 返回 0 分并置于排序尾部 |

## Test Strategy

- **单元测试**：scoring 各维度归一化与权重、fundamental 过滤阈值、backtest 收益计算与胜率统计。
- **回测正确性测试**：构造已知行情序列，验证持有期收益与命中判定。
- **Web 接口测试**：mock 筛选逻辑，验证 JSON 响应结构与错误响应。
- **小程序静态校验**：检查页面文件与接口封装引用完整性。

## References

[^1]: (https://developers.weixin.qq.com/miniprogram/dev/framework/) - 微信小程序开发文档
[^2]: (https://vip.stock.finance.sina.com.cn/) - 新浪财经行情与财务数据接口
