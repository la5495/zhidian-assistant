# 部署与 CI/CD 文档

> 目标：公网可访问、代码更新后自动生效、至少 7 天可用
> 部署平台：**魔搭创空间（ModelScope Studio，Docker 类型）**

---

## 1. 总体架构

```
┌──────────────┐      HTTPS       ┌─────────────────────────────┐
│   浏览器      │ ───────────────▶ │  魔搭创空间 (Docker, 7860)    │
│  Vue3 前端    │                  │  FastAPI + SQLite            │
└──────────────┘                  │  静态资源 = 前端构建产物       │
                                  │  /mnt/workspace/app.db       │
                                  └───────────┬─────────────────┘
                                              │ HTTPS
                                              ▼
                                  ┌─────────────────────────────┐
                                  │  DeepSeek API（对话/结构化）  │
                                  └─────────────────────────────┘
```

- 前端 `npm run build` 产物复制到 `backend/static/`，由 FastAPI 直接托管（同源，无跨域）
- 对话用 SSE 流式输出
- 数据采集在本地执行，采集结果随代码一起部署

---

## 2. 本地开发环境

### 2.1 后端

```bash
cd backend
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # 填入 DEEPSEEK_API_KEY
uvicorn app.main:app --reload --port 8010
```

> 本机 8000 端口可能被其他程序占用，开发环境统一使用 **8010**。

### 2.2 前端

```bash
cd front
npm install
npm run dev                 # http://localhost:5173，代理 /api 到 8010
```

### 2.3 本地验证

```bash
# 后端健康检查
curl http://127.0.0.1:8010/health
# 登录（评审账号）
curl -c cookies.txt -X POST http://127.0.0.1:8010/api/auth/login \
  -H "Content-Type: application/json" -d "{\"username\":\"remind\",\"password\":\"123456\"}"
```

---

## 3. 魔搭创空间部署要求（已确认）

| 项目 | 要求 |
|---|---|
| 类型 | Docker |
| 端口 | **必须监听 `0.0.0.0:7860`**（8080 被平台占用） |
| 请求头 | **禁止使用 `Authorization`、`X-modelscope-*`、`X-studio-*`** → 鉴权用 Cookie / `X-Token` |
| 持久化 | 仅 `/mnt/workspace` 跨重启保留 → SQLite 放这里 |
| 密钥 | 环境变量 / Secrets，禁止硬编码 |
| 构建 | 首次 Docker 构建约 3–5 分钟 |
| 重建 | Docker 类型 push 后需**手动触发部署** |
| 大文件 | 超过 100MB 使用 Git LFS |

### 3.1 环境变量

| 变量 | 必填 | 说明 |
|---|---|---|
| DEEPSEEK_API_KEY | 是 | 模型 API Key（Secret） |
| DEEPSEEK_BASE_URL | 否 | 默认 `https://api.deepseek.com/v1` |
| DEEPSEEK_MODEL | 否 | 默认 `deepseek-flash` |
| APP_SECRET | 是 | JWT 签名密钥（Secret，随机 32+ 位） |
| DATABASE_URL | 否 | 默认 `sqlite:////mnt/workspace/app.db` |
| UPLOAD_DIR | 否 | 默认 `/mnt/workspace/uploads` |
| CORS_ORIGINS | 否 | 开发期跨域白名单；线上同源可不填 |
| REVIEW_USERNAME | 否 | 默认 `remind` |
| REVIEW_PASSWORD | 否 | 默认 `123456` |

### 3.2 Dockerfile（多阶段构建）

仓库根目录 `Dockerfile` 分两个阶段：

1. **前端构建**：`node:22-slim` 中 `npm ci && npm run build`，产出 `front/dist`
2. **后端运行时**：`python:3.11-slim` 安装依赖，复制 `backend/` 与前端产物到 `backend/static`

这样魔搭创空间只需要推送**源码 + Dockerfile**，平台构建时自动编译前端，无需在本地提交 `dist`。

配套 `.dockerignore` 已排除：

- `backend/.env`（密钥）
- `backend/.venv`、`backend/app.db`、`backend/uploads`
- `front/node_modules`、`front/dist`
- 测试与预览产物

> 完整内容以仓库根目录 `Dockerfile` 为准。

---

## 4. CI/CD

### 4.1 目标

- 推送到 `main` → 自动构建前端 + 后端镜像
- 自动部署到魔搭创空间（或产出可手动上传的制品）
- 线上版本与 Git commit 一一对应

### 4.2 GitHub Actions（已实现）

工作流文件：`.github/workflows/ci.yml`

- **test-build**：安装后端依赖 → 运行 pytest → 构建前端 → 构建 Docker 镜像
- **deploy**（仅 main 分支）：
  1. 把源码推送到魔搭创空间 Git 仓库
  2. 调用魔搭部署接口触发重建

需要在仓库 Settings → Secrets 中配置：

| Secret | 说明 |
|---|---|
| `MODELSCOPE_TOKEN` | 魔搭访问令牌 |
| `MODELSCOPE_STUDIO` | 创空间标识，形如 `owner/repo` |

> 若暂未配置自动部署，可先手动上传/推送，平台控制台点「部署」。Docker 类型创空间 push 后不会自动重建，必须触发部署。

### 4.3 魔搭部署方式（二选一）

**方式 A：Git 推送（推荐给个人项目）**

```bash
# 创空间仓库地址（token 不要提交到代码库）
git remote add modelscope https://oauth2:<MS_TOKEN>@www.modelscope.cn/studios/<owner>/<repo>.git
git push modelscope main
# 然后在创空间页面点击「部署 / 重新构建」
```

**方式 B：OpenAPI 触发**

```bash
curl -X POST "https://modelscope.cn/openapi/v1/studios/<owner>/<repo>/deploy" \
  -H "Authorization: Bearer $MODELSCOPE_API_KEY"
# 轮询部署状态，查看构建/运行日志
```

> 注意：Docker 类型创空间 push 后不会自动重建，需要触发部署接口或在控制台点部署。

### 4.4 线上版本标记

- 每次部署记录 commit SHA
- README 与提交材料中注明：**线上版本 = commit `<sha>`**
- 建议在导航栏或页脚展示版本号（如 `v1.0.0 · <short sha>`）

**魔搭上的落地方式：**

1. 在创空间 **Variables**（非 Secret）中设置 `GIT_SHA=<本次部署的 commit>`
2. `/health` 会返回 `{"status":"ok","version":"1.0.0","commit":"<sha>"}`
3. 把该 commit 回填到 `提交说明.md`

> 注意：魔搭网关会拦截**默认 curl UA**，命令行验证 `/health` 时必须带浏览器 UA：
> `curl -A "Mozilla/5.0 ..." https://<空间地址>/health`。
> 浏览器 / iframe 内访问不受影响。

---

## 5. 数据与持久化

| 内容 | 位置 | 说明 |
|---|---|---|
| SQLite | `/mnt/workspace/app.db` | 跨重启保留 |
| 上传简历 | `/mnt/workspace/uploads/` | 仅服务端读取，不公开 |
| 种子岗位 | `backend/data/public_jobs_raw.json` | 随镜像分发，首次启动导入 |
| 采集脚本 | `backend/scripts/collect_public.py` | 本地/服务器运行，结果提交入库 |

**注意：** 创空间转移或重命名会丢失 `/mnt/workspace` 数据，需重新导入种子数据。

---

## 6. 健康检查与日志

- 健康检查：`GET /health` → `{"status":"ok"}`
- 启动日志：数据库初始化、种子账号、岗位导入条数、快照时间
- 关键日志：登录、简历上传、匹配、对话请求（不含简历正文与密码）
- 错误日志：统一异常处理，返回 `error.code`

---

## 7. 安全与合规

- 密码哈希存储；JWT 使用 HttpOnly Cookie
- 上传文件类型/大小校验（PDF/DOCX，≤10MB），文件名随机化
- 接口鉴权与越权校验（只能访问自己的简历/会话）
- 采集遵守 robots，限速 ≥1.5s/请求，不绕过登录
- 模型 Key 只存环境变量 / Secrets，不写代码与文档
- 简历内容不对外公开、不用于训练

---

## 8. 上线检查清单

- [ ] `/health` 返回 ok
- [ ] 评审账号 `remind / 123456` 可登录
- [ ] 对话 SSE 正常流式输出
- [ ] 岗位列表 / 详情 / 匹配依据正常
- [ ] 简历上传解析可用
- [ ] 手机端可用
- [ ] 线上版本 commit 已记录
- [ ] 7 天内可访问（日历提醒）
