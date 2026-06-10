# Contributing to NovelForge AI

感谢你对 NovelForge AI 的关注。为了让公开仓库更容易维护，请在提交 Issue 或 Pull Request 前先阅读本文件。

## 贡献方式

- Bug 修复
- 文档完善
- 测试补充
- 可配置化改进
- 开源发布整备与仓库清理

## 提交前准备

1. 先创建 Issue，或在已有 Issue 中说明你的改动计划
2. 从最新主分支切出特性分支
3. 在本地完成修改、验证和必要的文档更新
4. 提交 Pull Request，并说明改动背景、实现方案和验证结果

## 开发环境

### 后端

```bash
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 前端

```bash
cd frontend
npm ci
cd ..
```

### 环境变量

```bash
cp .env.example .env
```

请仅在本地 `.env` 中填写真实凭据，不要将任何真实密钥提交到仓库。

## 建议的验证步骤

至少执行以下命令中的适用项：

```bash
source .venv/bin/activate
pytest
```

```bash
cd frontend
npm run lint
```

如你的改动涉及实际生成流程、调度器或接口联调，可补充：

```bash
python src/smoke_test.py
```

## 提交规范

- 保持改动聚焦，不在同一个 PR 中混入无关重构
- 更新与实现相关的 README、注释或配置模板
- 新增环境变量时，同时更新 `.env.example` 与 README
- 新增依赖时，同时更新 `requirements.txt` 或前端依赖说明
- 对行为变化、兼容性影响和迁移步骤给出明确说明

## 开源仓库边界

Pull Request 不应包含以下内容：

- 真实 API Key、账号、Cookie、Token 或其他凭据
- 私有语料、版权受限原文、业务样本数据
- 运行态产物、日志、缓存、索引文件
- 本地模型权重、训练中间产物、机器相关配置

如果你的改动依赖私有资源，请提供可公开的替代方案、模板文件或最小示例，而不是直接提交原始内容。

## 代码与文档风格

- Python 代码保持简洁、显式、易读
- 前后端配置项优先做成可覆盖，不依赖固定本机路径
- 文档优先说明“最小可运行路径”和“可选增强路径”
- 面向开源发布的说明必须与仓库当前实现保持一致

## Pull Request 说明建议

建议在 PR 描述中覆盖以下信息：

- 改动目的
- 主要文件
- 配置或依赖变化
- 验证方式
- 潜在风险或后续工作

感谢你的贡献。
