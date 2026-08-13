# 部署到免费容器平台

本工具（Python 后端 + 原生 JS 前端）可部署到任意支持 Python 的容器托管平台，获得 24 小时在线的访问网址。推荐 **Railway** 或 **Render**（均有免费额度）。

> 与 showcase 发布不同，这些平台容器**可以访问公网**，因此腾讯/新浪行情数据源可用，实时选股功能完整。

## 部署前准备

1. 注册 [Railway](https://railway.app/) 或 [Render](https://render.com/) 账号
2. 需要一个 GitHub 账号（平台通过 GitHub 仓库拉取代码，或使用 CLI 上传）

## 方案 A：Railway（推荐，免费额度 500 小时/月）

### 方式 1：GitHub 仓库（最简单）

```bash
# 1. 在 GitHub 新建一个仓库，把本项目代码推上去
#    项目根目录需包含：screener/、web/、requirements.txt、railway.toml
git init
git add -A
git commit -m "initial"
git remote add origin https://github.com/<你的用户名>/technical-pattern-screener.git
git push -u origin main
```

```bash
# 2. 登录 Railway → New Project → Deploy from GitHub repo → 选择该仓库
#    平台自动检测 Python（railway.toml 已配置启动命令）
#    无需额外配置，部署完成后 Railway 自动分配 https://<项目名>.up.railway.app 域名
```

### 方式 2：Railway CLI 上传（无 GitHub 仓库时）

```bash
npm install -g @railway/cli
railway login          # 浏览器授权
cd <项目根目录>
railway init           # 新建项目
railway up             # 上传并部署，自动检测 Python 并执行 railway.toml 启动命令
railway domain         # 获取公网域名
```

## 方案 B：Render

```bash
# 1. 同样把代码推到 GitHub（见方案 A 方式 1）
# 2. Render 控制台 → New → Web Service → 连接 GitHub 仓库
#    平台自动检测：
#    - Build Command:  pip install -r requirements.txt（自动）
#    - Start Command:  python -m screener.api（Procfile 已配置，可留空自动读取）
# 3. Render 免费实例有冷启动延迟（闲置 15 分钟休眠，再次访问需等 1 分钟左右）
```

## 部署后验证

1. 访问平台分配的域名，应看到「技术形态选股工具」页面
2. 点击「开始选股」应能正常返回全市场筛选结果
3. 后端健康检查：访问 `<你的域名>/api/health` 应返回 `{"status": "ok"}`

## 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `PORT` | 平台注入的监听端口（Railway/Render 自动设置） | 8000 |

无需其他环境变量，代码已适配 `PORT` 自动监听。

## 注意事项

- **免费额度**：Railway 500 小时/月（约 20 天全时运行），Render 750 小时/月；超出后实例暂停，下月恢复
- **冷启动**：免费实例闲置休眠后首次访问有延迟（Railway 数秒，Render 约 1 分钟）
- **行情数据**：容器有外网，腾讯/新浪接口可正常访问；若数据源变更导致失败，页面会显示友好错误
- **持久化**：本工具无用户数据写入，纯只读查询，无持久化需求
