// app.js 小程序入口：配置后端地址与全局数据
App({
  globalData: {
    // 后端接口地址：部署后改为你的域名，如 https://api.example.com
    // 本地开发可用 http://127.0.0.1:8000（需在微信开发者工具关闭"不校验合法域名"）
    baseUrl: "https://your-backend-domain.example.com"
  },
  onLaunch() {
    console.log("选股小程序启动");
  }
});
