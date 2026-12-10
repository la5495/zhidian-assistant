# 职点迷津 · AI 求职助手

面向大学生的央国企 AI 求职助手：基于职点迷津真实岗位数据，逐条核对学历、专业、应届身份、政治面貌、外语与截止时间，只推荐**真正能报名**的岗位；每条结论都附岗位原文证据，信息不足时标记「需确认」。

## 功能

- **三态资格匹配**：可报名 / 需确认 / 不可报名，逐条给出依据
- **证据可追溯**：结论引用岗位原文，岗位带原始链接与采集时间
- **AI 多轮对话**：SSE 流式输出，随回复附带岗位卡
- **简历解析核对**：PDF / DOCX 上传，逐字段可编辑，显示原文出处与冲突
- **注册登录**：评审账号 `remind / 123456`
- **响应式设计**：桌面与移动端适配

## 技术栈

| 层 | 技术 |
|---|---|
| 前端 | Vue 3 + Vite + Vue Router + Pinia |
| 后端 | FastAPI + SQLAlchemy + SQLite（可切 MySQL） |
| 模型 | DeepSeek（OpenAI 兼容 API），流式输出 |
| 部署 | 魔搭创空间（Docker，端口 7860），GitHub Actions CI/CD |

## 目录结构

```
├── 需求文档/        需求规格说明书、用户故事
├── 原型图/          HTML 高保真原型 + 预览截图
├── 开发文档/        接口文档、数据库设计、数据采集说明、部署与 CI/CD
├── front/           Vue3 前端
├── backend/         FastAPI 后端 + 采集脚本 + 岗位数据
├── test/            pytest 接口/单元测试 + Playwright E2E
├── Dockerfile       多阶段构建（前端 + 后端）
└── .github/workflows/ci.yml
```

## 本地启动

### 1. 后端（8010）

```bash
cd backend
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        # 填写 DEEPSEEK_API_KEY、APP_SECRET
uvicorn app.main:app --reload --port 8010
```

首次启动会自动：
- 建表
- 创建评审账号 `remind / 123456` 与示例档案
- 导入 `backend/data/public_jobs_raw.json`（54 个公开岗位）

### 2. 前端（5173，代理 /api 到 8010）

```bash
cd front
npm install
npm run dev
```

打开 http://127.0.0.1:5173

### 3. 生产模式（7860，与魔搭一致）

```bash
cd front && npm run build
cd ..
mkdir -p backend/static && cp -r front/dist/* backend/static/
cd backend && uvicorn app.main:app --host 0.0.0.0 --port 7860
```

打开 http://127.0.0.1:7860

## 更新岗位数据（评测方提供 / 后续补采）

通用导入脚本支持 **JSON / CSV / Excel**，中英文表头自动映射，按 `source_job_id` 去重（已存在则更新），每次导入生成新的采集快照。

```bash
# 1. 先预览，不写库
python backend/scripts/import_jobs.py --source 新数据.xlsx --dry-run

# 2. 导入本地 SQLite（backend/app.db）
cd backend
.venv\Scripts\python scripts/import_jobs.py --source ..\新数据.xlsx \
  --database-url sqlite:///./app.db \
  --mode evaluator-provided \
  --coverage-note "评测方提供，2026-12-10 导入"
```

支持的常见表头：岗位名称 / 公司 / 单位性质 / 工作地点 / 学历 / 专业要求 / 招聘类型 / 截止时间 / 薪资 / 原始链接 / 岗位职责。

> 线上 SQLite 位于魔搭 `/mnt/workspace/app.db`。拿到新数据后，可先在本地导入生成新的 `app.db` 再上传，或在创空间内运行同一脚本。

## 测试

```bash
# 后端单元 + 接口测试（使用临时数据库，不调用真实模型）
cd backend
.venv\Scripts\python -m pytest ..\test\backend -q

# 前端 E2E（需先启动前后端）
python test\app_e2e.py
```

## 部署到魔搭创空间

1. 创建 **Docker 类型**创空间，绑定阿里云账号并实名认证
2. 在创空间设置 Secrets：
   - `DEEPSEEK_API_KEY`：模型 Key
   - `APP_SECRET`：随机 32+ 位字符串
   - `DATABASE_URL=sqlite:////mnt/workspace/app.db`
   - `UPLOAD_DIR=/mnt/workspace/uploads`
3. 推送代码到创空间 Git 仓库，或直接在控制台上传
4. 触发部署（Docker 类型需手动/API 触发重建）
5. 访问创空间地址，用 `remind / 123456` 登录

> 详细步骤与 CI/CD 说明见 `开发文档/部署与CI-CD文档.md`。

## 数据说明（重要）

- 真实采集：**54 个公开岗位**，采集时间 **2026-12-09 19:30（+08:00）**
- 演示模拟：**15 条演示岗位**（`backend/data/demo_jobs.json`），界面标注「演示数据」，**非职点迷津真实岗位**
- 当前岗位库合计 **69 条**（54 真实 + 15 演示）
- 站点总量约 **8.9 万**（4444 页 × 20），第 2 页起与详情页需登录
- 未绕过登录，仅采集 robots 允许的公开页面
- 完整详情未获取，因此大量真实岗位会被判为「需确认」——这是如实反映，不是缺陷掩盖
- 详见 `开发文档/数据采集说明.md`

## 安全提醒

- `backend/.env` 已被 `.gitignore` / `.dockerignore` 排除，**不要提交**
- 若模型 Key 曾在聊天/截图中出现，请在提交前**轮换该 Key**
- 简历只在本系统内用于匹配，不对外公开

## 已知问题

见 `提交说明.md` 的「未完成与已知问题」章节。
