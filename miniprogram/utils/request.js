// utils/request.js 接口封装：统一拼接 baseUrl 与错误处理
const app = getApp();

function request(path, data = {}) {
  const baseUrl = (app && app.globalData && app.globalData.baseUrl) || "";
  return new Promise((resolve, reject) => {
    wx.request({
      url: baseUrl + path,
      data,
      method: "GET",
      success(res) {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data);
        } else {
          reject(new Error(`请求失败：HTTP ${res.statusCode}`));
        }
      },
      fail(err) {
        reject(new Error("网络请求失败，请检查后端服务是否可用"));
      }
    });
  });
}

module.exports = {
  screen(params) {
    return request("/api/screen", params);
  },
  backtest(params) {
    return request("/api/backtest", params);
  }
};
