// pages/result/result.js 结果列表页：策略切换与选股结果展示
const { screen } = require("../../utils/request");

Page({
  data: {
    strategy: "A",
    strategyTabs: [
      { key: "A", label: "条件A·涨停背景" },
      { key: "B", label: "条件B·量比换手" }
    ],
    loading: false,
    summary: "",
    rows: []
  },

  onLoad() {
    this.runScreen();
  },

  onPullDownRefresh() {
    this.runScreen().finally(() => wx.stopPullDownRefresh());
  },

  switchStrategy(e) {
    const strategy = e.currentTarget.dataset.key;
    this.setData({ strategy });
  },

  goDetail(e) {
    const symbol = e.currentTarget.dataset.symbol;
    wx.navigateTo({ url: `/pages/detail/detail?symbol=${symbol}` });
  },

  runScreen() {
    this.setData({ loading: true, summary: "选股进行中，请稍候..." });
    return screen({})
      .then((data) => {
        const s = data.summary;
        const rows = data.results[this.data.strategy] || [];
        this.setData({
          loading: false,
          summary: `全市场 ${s.total_stocks} 只 · 条件A命中 ${s.strategy_a_hits} 只 · 条件B命中 ${s.strategy_b_hits} 只`,
          rows
        });
      })
      .catch((err) => {
        this.setData({ loading: false, summary: err.message });
      });
  }
});
