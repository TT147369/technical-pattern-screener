# Requirements Document

## Introduction

本规格为技术形态选股工具（technical-pattern-stock-screener）的增强扩展，包含五项能力：打分排序、基本面筛选、策略回测、Web 应用版、微信小程序代码包。增强功能在现有两套独立策略（条件 A 涨停背景 / 条件 B 量比换手率）基础上迭代，不破坏既有 CLI 能力。

## Glossary

- **系统（System）**：技术形态选股工具及增强模块。
- **条件 A（Strategy A）**：形态条件 + 近 20 日涨停背景 + 排除规则。
- **条件 B（Strategy B）**：形态条件 + 量比 ≥ 2 且换手率 ≥ 2% + 排除规则。
- **打分排序（Scoring）**：对命中股票按强度指标加权计算综合得分并排序。
- **基本面指标（Fundamental）**：ROE、净利润增速、市盈率 PE、市净率 PB 等财务指标。
- **回测（Backtest）**：以历史数据模拟策略选股，统计持有期收益、胜率与盈亏比。
- **Web 应用版（Web App）**：轻量单页 Web 界面，浏览器访问选股结果。
- **小程序代码包（Mini Program）**：微信小程序工程源码。

## Requirements

### Requirement 1: 打分排序

**User Story:** AS 选股者，I want 系统对命中股票计算综合强度得分并排序，SO THAT 我优先关注更强的标的。

#### Acceptance Criteria

1. WHEN 某股票通过条件 A 或条件 B 的全部筛选，THEN 系统 SHALL 依据涨幅、量比、换手率、市值等指标计算综合得分。
2. WHEN 系统计算综合得分，THEN 系统 SHALL 对得分降序排列并支持输出 Top N（默认全量）。
3. WHEN 系统输出排序结果，THEN 系统 SHALL 在结果中包含综合得分字段。
4. WHEN 系统无法计算某项指标（字段缺失），THEN 系统 SHALL 以中性值替代该指标得分，且 SHALL 不中断排序。

### Requirement 2: 基本面筛选

**User Story:** AS 选股者，I want 系统基于基本面指标过滤或展示候选股票，SO THAT 我获得质地更优的标的。

#### Acceptance Criteria

1. WHEN 系统获取股票实时行情，THEN 系统 SHALL 一并获取 PE、PB 指标。
2. WHEN 系统需要 ROE 或净利润增速，THEN 系统 SHALL 从财务接口获取对应数值。
3. WHEN 用户启用基本面过滤，THEN 系统 SHALL 仅保留满足阈值（如 ROE ≥ 某值、净利润增速 ≥ 某值）的股票。
4. WHEN 系统输出结果，THEN 系统 SHALL 在结果中包含已获取的基本面字段。
5. WHEN 基本面数据缺失或不可用，THEN 系统 SHALL 记录缺失并跳过该股票的基本面判定，且 SHALL 不中断筛选流程。

### Requirement 3: 策略回测

**User Story:** AS 选股者，I want 系统用历史数据回测条件 A 与条件 B，SO THAT 我了解两套策略的历史表现。

#### Acceptance Criteria

1. WHEN 用户发起回测，THEN 系统 SHALL 在指定历史区间内逐交易日运行条件 A 与条件 B 的筛选。
2. WHEN 某交易日某股票命中某套条件，THEN 系统 SHALL 记录该股票在持有期（如 5/10 个交易日）后的收益。
3. WHEN 回测完成，THEN 系统 SHALL 输出每套策略的交易次数、平均收益、胜率（收益 > 0 占比）与盈亏比。
4. WHEN 回测区间无历史行情数据，THEN 系统 SHALL 跳过该交易日并继续。
5. WHEN 历史行情数据不足（如新股），THEN 系统 SHALL 跳过该股票且 SHALL 不纳入统计。
6. WHEN 回测默认区间为近 1 年，THEN 系统 SHALL 允许用户通过参数指定区间。

### Requirement 4: Web 应用版

**User Story:** AS 选股者，I want 通过浏览器访问选股工具，SO THAT 我在手机或电脑上查看选股结果。

#### Acceptance Criteria

1. WHEN 用户访问 Web 应用，THEN 系统 SHALL 提供轻量单页界面展示条件 A 与条件 B 的选股结果表格。
2. WHEN 用户在 Web 界面操作，THEN 系统 SHALL 支持按策略切换、按得分排序、查看结果详情。
3. WHEN Web 应用请求数据，THEN 系统 SHALL 通过后端接口返回 JSON 数据。
4. WHEN 后端筛选过程出错，THEN 系统 SHALL 返回错误信息且界面 SHALL 显示友好提示。

### Requirement 5: 小程序代码包

**User Story:** AS 选股者，I want 微信小程序源码工程，SO THAT 我可在微信开发者工具中导入并发布。

#### Acceptance Criteria

1. WHEN 系统交付小程序代码包，THEN 该包 SHALL 包含小程序前端页面（选股结果列表、详情）。
2. WHEN 系统交付小程序代码包，THEN 该包 SHALL 包含与后端接口对接的数据请求封装。
3. WHEN 用户导入小程序工程，THEN 系统 SHALL 提供 README 说明配置后端域名与发布步骤。
4. WHEN 小程序后端依赖本工具服务，THEN 系统 SHALL 说明后端部署方式（复用 Web 应用后端接口）。
