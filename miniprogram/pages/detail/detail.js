// pages/detail/detail.js 个股详情页：从缓存结果中展示个股详情
const { screen } = require("../../utils/request");

Page({
  data: {
    symbol: "",
    info: null
  },

  onLoad(options) {
    this.setData({ symbol: options.symbol || "" });
    this.loadDetail();
  },

  loadDetail() {
    const symbol = this.data.symbol;
    if (!symbol) {
      this.setData({ info: { name: "未知", error: "缺少股票代码" } });
      return;
    }
    screen({})
      .then((data) => {
        const found =
          (data.results.A || []).find((r) => r.symbol === symbol) ||
          (data.results.B || []).find((r) => r.symbol === symbol);
        this.setData({ info: found || { name: symbol, error: "该股票当前未命中任何策略" } });
      })
      .catch((err) => {
        this.setData({ info: { name: symbol, error: err.message } });
      });
  }
});
