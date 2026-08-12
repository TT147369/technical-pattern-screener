# Task List: 选股工具增强功能

Feature Name: screener-enhancement

## 1. 打分排序

- [x] 1.1 实现 scoring.py 综合得分计算（涨幅/量比/换手率/市值/涨停强度）
- [x] 1.2 实现 rank_results Top N 排序
- [x] 1.3 编写打分排序单元测试
- [x] 1.4 CLI 接入得分字段与排序输出

## 2. 基本面筛选

- [x] 2.1 实现 fundamental.py（腾讯 PE/PB 提取 + 新浪财务指标）
- [x] 2.2 实现按 ROE/净利润增速阈值过滤
- [x] 2.3 编写基本面模块单元测试
- [x] 2.4 CLI 接入可选基本面过滤参数

## 3. 策略回测

- [x] 3.1 实现 backtest.py 逐交易日回测引擎
- [x] 3.2 实现持有期收益、胜率、盈亏比统计
- [x] 3.3 编写回测单元测试（构造已知序列验证）
- [x] 3.4 CLI 接入回测命令（默认近1年）

## 4. Web 应用版

- [x] 4.1 实现 Web 后端 api.py（/api/screen、/api/backtest）
- [x] 4.2 实现 Web 前端 index.html（策略切换、结果表、排序、回测摘要）
- [x] 4.3 部署启动脚本与端口预览
- [x] 4.4 编写 Web 接口测试

## 5. 小程序代码包

- [x] 5.1 生成小程序工程骨架（app.js/pages/utils）
- [x] 5.2 实现结果列表页与详情页
- [x] 5.3 编写 README（后端配置与发布步骤）
