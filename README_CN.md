# NovelForge AI

NovelForge AI 是一个面向长篇小说生产流程的多 Agent 创作系统。仓库当前提供 FastAPI 后端、Next.js 前端，以及围绕选题、立项、章节生产、调度和风格模板的一组工程化能力。

For the English version, see [README.md](README.md).

## 项目状态

NovelForge AI 聚焦于把长篇小说创作变成一套可复用、可调度、可持续迭代的工程化生产流程。

- 面向生产的多 Agent 小说创作工作流
- 作者模板与风格引导能力
- 对数据、模型和密钥做了适合公开仓库的边界控制

## 核心能力

- 小说项目创建、列表查询、导出和删除
- 章节创建、调度执行、状态追踪和重试/回滚
- 作者风格模板库与模板推荐能力
- 章节完稿检查、图谱与进度视图
- 接入 DashScope 云模型

## 技术栈

- 后端：FastAPI、Pydantic、Loguru
- 前端：Next.js 16、React 19、TypeScript
- LLM：DashScope（必需）
- 检索与风格索引：txtai、sentence-transformers（可选增强）

## 仓库结构

```text
.
├── src/                # FastAPI 服务、调度器与核心业务
├── frontend/           # Next.js 前端
├── scripts/            # 启动、公开示例数据、工具脚本
├── tests/              # Python 测试
├── data/               # 本地数据目录（开源发布时应仅保留公开示例）
├── requirements.txt    # Python 依赖与可选增强说明
└── .env.example        # 后端环境变量模板
```

## 环境要求

- Python 3.11 或更高版本
- Node.js 20 或更高版本
- npm 10 或更高版本
- DashScope API Key

## 快速开始

### 1. 安装后端依赖

```bash
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

如需启用风格索引增强，请额外安装：

```bash
pip install txtai sentence-transformers
```

### 2. 安装前端依赖

```bash
cd frontend
npm ci
cd ..
```

### 3. 配置环境变量

复制根目录模板并填写你自己的密钥：

```bash
cp .env.example .env
```

根目录 `.env` 由后端读取，当前包含以下配置项：

- `DASHSCOPE_API_KEY`：必填
- `DASHSCOPE_MODEL`：可选，默认 `qwen3-max`
- `DASHSCOPE_ENABLE_THINKING`：可选，是否启用思考模式
- `WRITING_ENV`：可选，`dev`、`prod` 或 `test`
- `BACKEND_HOST` / `BACKEND_PORT` / `BACKEND_RELOAD`：后端监听地址与热更新
- `FRONTEND_HOST` / `FRONTEND_PORT`：供本地脚本与默认推导使用
- `CORS_ALLOW_ORIGINS`：逗号分隔的后端 CORS 白名单
前端支持以下可选环境变量，建议写入 `frontend/.env.local`：

```bash
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_API_CANDIDATES=http://127.0.0.1:8000,http://localhost:8001
NEXT_PUBLIC_API_DISCOVERY=true
NEXT_PUBLIC_API_DISCOVERY_PORTS=8000,8001
```

### 4. 启动后端

```bash
source .venv/bin/activate
python -m uvicorn src.main:app --host 127.0.0.1 --port 8000 --reload
```

启动后可访问：

- API 根路径：`http://localhost:8000/`
- OpenAPI 文档：`http://localhost:8000/docs`

### 5. 启动前端

```bash
cd frontend
npm run dev -- -p 3000
```

浏览器访问 `http://localhost:3000`。

### 6. 一键启动脚本

仓库提供了 `scripts/start_services.sh`。脚本默认只做端口占用检测并给出提示，不会强制关闭已有进程；只有显式设置 `KILL_EXISTING_SERVICES=true` 时，才会尝试释放目标端口。

示例：

```bash
BACKEND_HOST=127.0.0.1 FRONTEND_HOST=127.0.0.1 ./scripts/start_services.sh
```

如果端口冲突，也可以直接切换端口：

```bash
BACKEND_PORT=8010 FRONTEND_PORT=3010 ./scripts/start_services.sh
```

## 依赖说明

`requirements.txt` 采用“基础运行依赖 + 可选增强依赖说明”的写法：

- 基础运行依赖：安装后即可启动 FastAPI 服务、调用 DashScope，并执行常规 API 功能
- 可选增强依赖：仅在启用向量索引和风格检索时需要额外安装
- 测试依赖：用于贡献者在本地执行 `pytest`

## 测试与验证

建议至少执行以下检查：

```bash
source .venv/bin/activate
pytest
```

如需做接口级验证，可在配置好环境变量后运行：

```bash
python src/smoke_test.py
```

注意：`src/smoke_test.py` 会实际启动服务并调用生成接口，通常需要可用的模型配置与有效密钥。

## 数据与模型准备

开源发布场景下，建议遵循以下边界：

- 不提交真实 `.env`、云端密钥或账号凭据
- 不提交私有小说语料、版权受限原文或业务运行态数据
- 不提交本地模型权重、索引缓存、训练中间产物
- 仅保留最小公开示例数据，私有数据由使用者在本地自行准备

如果你需要在本地接入私有参考语料、风格 DNA、索引库或本地模型，请自行放入相应目录，并确保这些内容被忽略，不要直接提交到公开仓库。

本仓库的开源版不再提供任何外站小说爬取能力；参考文本请通过用户自行整理的本地数据，或使用 `scripts/download_reference_novel.py` 生成公开示例数据。

## 常见问题

### 后端启动时报缺少 `DASHSCOPE_API_KEY`

检查根目录 `.env` 是否存在，并确认已填写真实可用的 `DASHSCOPE_API_KEY`。

### 前端访问不到后端

优先检查：

- 后端是否实际运行在 `8000` 或 `8001`
- `frontend/.env.local` 中是否显式设置了 `NEXT_PUBLIC_API_BASE_URL`
- 浏览器是否能访问 `http://localhost:8000/openapi.json`

## 贡献

欢迎通过 Issue 和 Pull Request 参与贡献。提交改动前，请先阅读根目录 `CONTRIBUTING.md`。

## 许可证

本项目采用 MIT License，详见 `LICENSE`。
