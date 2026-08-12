# 技术形态选股小程序

微信小程序代码包，对接 Web 应用版后端（`screener/api.py`）提供的选股与回测接口。

## 目录结构

```
miniprogram/
├── app.js                  # 入口，配置后端 baseUrl
├── app.json                # 全局配置（页面注册、导航栏）
├── sitemap.json
├── project.config.json     # 微信开发者工具项目配置
├── pages/
│   ├── result/             # 选股结果列表页（策略切换）
│   └── detail/             # 个股详情页
└── utils/
    └── request.js          # wx.request 接口封装（/api/screen、/api/backtest）
```

## 配置后端地址

小程序端不包含任何选股逻辑，所有计算均由后端完成。修改 `app.js` 中的 `baseUrl`：

```js
globalData: {
  baseUrl: "https://your-backend-domain.example.com"
}
```

### 本地调试

1. 在项目根目录启动后端：

   ```bash
   python -m screener.api --port 8000
   ```

2. 在微信开发者工具中导入 `miniprogram/` 目录。
3. 勾选「详情 → 本地设置 → 不校验合法域名、web-view（业务域名）、TLS 版本以及 HTTPS 证书」。
4. 将 `baseUrl` 改为 `http://127.0.0.1:8000`。

## 部署后端

后端复用 Web 应用版接口，任意支持 Python 3.11+ 的服务器均可：

```bash
pip install -r requirements.txt
python -m screener.api --port 8000
```

建议前置 Nginx 并配置 HTTPS 与域名（微信要求请求域名必须为 HTTPS 且在后台登记）。

## 发布流程

1. 准备一个已认证的微信小程序账号（**个人主体无法通过"金融证券"类目审核**，需企业/组织主体）。
2. 在 [微信公众平台](https://mp.weixin.qq.com/) 注册小程序并完成认证。
3. 开通「服务类目」中与金融证券相关的类目，或选择可匹配的「工具」类目（以平台实际要求为准）。
4. 在「开发 → 开发管理 → 服务器域名」中登记后端 HTTPS 域名（request 合法域名）。
5. 用微信开发者工具打开本工程，将 `baseUrl` 指向已部署域名。
6. 点击「上传」生成体验版，扫码预览后提交审核。

## 说明

- 本代码包仅为展示层，选股/打分/基本面/回测逻辑全部位于后端，小程序端不做任何筛选规则重复实现。
- 默认 `appid` 为 `touristappid`（游客模式），发布前需替换为你的小程序 AppID。
