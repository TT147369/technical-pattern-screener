# Requirements Document

## Introduction

本工具为基于技术面形态的 A 股选股筛选器。用户提供两套独立运行的技术形态选股条件（条件 A 与条件 B），两套条件共享形态筛选（长上下影线 + 小实体 + 温和涨幅）与风控排除规则（非创业板、市值小于 200 亿、非 ST），差异仅在于活跃度判定：条件 A 要求近 20 个交易日内存在涨停，条件 B 要求当日量比 ≥ 2 且换手率 ≥ 2%。工具分别运行两套条件，各输出一套结果列表和 CSV 文件，供用户手动运行查看。

## Glossary

- **系统（System）**：技术形态选股工具，即本产品。
- **目标股票（Target Stock）**：经过某套条件的全部筛选规则过滤后仍被保留的股票。
- **条件 A（Strategy A）**：第一套选股条件，活跃度判定为"近 20 个交易日内存在涨停"。
- **条件 B（Strategy B）**：第二套选股条件，活跃度判定为"当日量比 ≥ 2 且换手率 ≥ 2%"。
- **当日涨幅（Daily Gain）**：股票当日收盘价相对前一交易日收盘价的涨跌幅，计算公式为 `(当日收盘价 - 前日收盘价) / 前日收盘价`。
- **上影线比率（Upper Shadow Ratio）**：`(当日最高价 - 当日收盘价) / 当日收盘价`。
- **下影线比率（Lower Shadow Ratio）**：`(当日开盘价 - 当日最低价) / 当日收盘价`。
- **实体比率（Body Ratio）**：`|当日收盘价 - 当日开盘价| / 当日收盘价`。
- **涨停（Limit Up）**：当日收盘价达到交易所规定的涨停幅度。
- **量比（Volume Ratio）**：当日成交量相对近 5 日平均成交量的比值，取实时行情快照数据。
- **换手率（Turnover Rate）**：当日成交股数占流通股本的比例，取实时行情快照数据。
- **创业板（ChiNext）**：股票代码以 `300` 或 `301` 开头的板块。
- **ST 股票（ST Stock）**：股票名称包含 `ST` 或 `*ST` 的股票。
- **交易日（Trading Day）**：沪深交易所正常开市交易日。

## Requirements

### Requirement 1: 形态条件筛选（两套条件共享）

**User Story:** AS 选股者，I want 系统按给定技术形态条件过滤沪深主板股票，SO THAT 我仅获得形态匹配的目标股票。

#### Acceptance Criteria

1. WHEN 系统对某股票计算当日涨幅，THEN 系统 SHALL 保留 `3% ≤ 当日涨幅 ≤ 8%`（含边界）的股票。
2. WHEN 系统对某股票计算上影线比率，THEN 系统 SHALL 保留上影线比率 `> 1%` 的股票。
3. WHEN 系统对某股票计算下影线比率，THEN 系统 SHALL 保留下影线比率 `> 1%` 的股票。
4. WHEN 系统对某股票计算实体比率，THEN 系统 SHALL 保留实体比率 `< 0.5%` 的股票。
5. WHEN 系统同时评估上述四项形态条件，THEN 系统 SHALL 仅保留四项条件全部满足的股票。

### Requirement 2: 条件 A 活跃度筛选（涨停背景）

**User Story:** AS 选股者，I want 系统在条件 A 下校验股票近期是否存在涨停，SO THAT 我确保候选股票具备资金活跃背景。

#### Acceptance Criteria

1. WHEN 系统在条件 A 下获取目标股票最近 20 个交易日的历史数据，THEN 系统 SHALL 判断其中是否存在任意一个交易日的收盘价达到涨停幅度。
2. WHEN 目标股票最近 20 个交易日中存在涨停，THEN 系统 SHALL 保留该股票。
3. WHEN 目标股票最近 20 个交易日中不存在涨停，THEN 系统 SHALL 排除该股票。

### Requirement 3: 条件 B 活跃度筛选（量比与换手率）

**User Story:** AS 选股者，I want 系统在条件 B 下校验股票的当日活跃度指标，SO THAT 我确保目标股票当日具备充分的资金关注度。

#### Acceptance Criteria

1. WHEN 系统在条件 B 下从实时行情快照获取某股票的量比，THEN 系统 SHALL 保留量比 `≥ 2` 的股票。
2. WHEN 系统在条件 B 下从实时行情快照获取某股票的换手率，THEN 系统 SHALL 保留换手率 `≥ 2%` 的股票。
3. WHEN 某股票量比或换手率低于上述阈值，THEN 系统 SHALL 排除该股票。
4. WHEN 实时行情快照中某股票缺少量比或换手率数据，THEN 系统 SHALL 排除该股票。

### Requirement 4: 板块与个股排除规则（两套条件共享）

**User Story:** AS 选股者，I want 系统剔除不符合交易规则的板块和个股，SO THAT 最终结果符合我的风控要求。

#### Acceptance Criteria

1. WHEN 股票池限定为沪深主板，THEN 系统 SHALL 仅纳入沪市主板（代码以 `600`/`601`/`603`/`605` 开头）与深市主板（代码以 `000`/`001`/`002`/`003` 开头）股票。
2. WHEN 股票不属于沪深主板范围，THEN 系统 SHALL 排除该股票。
3. WHEN 股票名称为 ST 或 *ST（名称包含 `ST`），THEN 系统 SHALL 排除该股票。
4. WHEN 股票总市值大于或等于 200 亿元，THEN 系统 SHALL 排除该股票。
5. WHEN 股票总市值小于 200 亿元，THEN 系统 SHALL 保留该股票。

### Requirement 5: 两套条件独立运行与输出

**User Story:** AS 选股者，I want 系统分别运行条件 A 与条件 B，SO THAT 我能独立查看两套策略的选股结果。

#### Acceptance Criteria

1. WHEN 用户执行运行命令，THEN 系统 SHALL 分别运行条件 A 与条件 B 两套筛选流程。
2. WHEN 条件 A 完成筛选，THEN 系统 SHALL 输出条件 A 的目标股票列表与对应 CSV 文件。
3. WHEN 条件 B 完成筛选，THEN 系统 SHALL 输出条件 B 的目标股票列表与对应 CSV 文件。
4. WHEN 两套条件完成筛选，THEN 系统 SHALL 在结果中标识每条记录所属的策略（条件 A 或条件 B）。
5. WHEN 某套条件筛选结果为空，THEN 系统 SHALL 为该套条件输出"无符合条件的股票"提示，并且 SHALL 不产生空内容误导。

### Requirement 6: 结果输出

**User Story:** AS 选股者，I want 系统以清晰格式输出筛选结果，SO THAT 我能直接查看和保存目标股票。

#### Acceptance Criteria

1. WHEN 系统完成某套条件筛选，THEN 系统 SHALL 在控制台输出该套条件的目标股票列表，每条记录包含股票代码、股票名称、最新价、当日涨幅、总市值、上影线比率、下影线比率、实体比率、所属策略，以及条件 A 的近期涨停日期或条件 B 的量比与换手率。
2. WHEN 系统完成某套条件筛选，THEN 系统 SHALL 将上述字段写入 CSV 文件，文件保存到用户指定的输出目录，输出文件使用包含策略标识与运行日期的名称。
3. WHEN 系统运行失败（如数据源不可用），THEN 系统 SHALL 输出明确的错误信息，且 SHALL 退出并返回非零退出码。

### Requirement 7: 手动运行

**User Story:** AS 选股者，I want 通过命令行手动触发筛选，SO THAT 我可在盘中或收盘后按需运行。

#### Acceptance Criteria

1. WHEN 用户执行运行命令，THEN 系统 SHALL 立即开始两套条件的筛选流程。
2. WHEN 用户不指定输出目录，THEN 系统 SHALL 将 CSV 默认输出到当前工作目录。
3. WHEN 用户指定输出目录，THEN 系统 SHALL 将 CSV 输出到该指定目录。
4. WHEN 筛选流程耗时较长，THEN 系统 SHALL 在控制台显示进度信息，SO THAT 用户了解运行状态。
