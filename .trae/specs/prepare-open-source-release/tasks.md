# Tasks
- [x] Task 1: 建立开源安全基线
  - [x] SubTask 1.1: 盘点并移除仓库内真实凭据入口，改为 `.env.example` 模板与文档说明
  - [x] SubTask 1.2: 扩充根级 `.gitignore`，覆盖敏感文件、运行态目录、模型权重、训练中间产物和本地工具目录
  - [x] SubTask 1.3: 梳理需从公开仓库移出的目录与文件，并给出替代策略（示例数据、脚本、下载说明）

- [x] Task 2: 整理开源仓库内容边界
  - [x] SubTask 2.1: 调整参考数据准备脚本，去除开发机绝对路径与默认分发原始参考语料的行为
  - [x] SubTask 2.2: 统一“仓库保留内容”与“本地运行生成内容”的边界，确保运行态数据不再作为默认仓库内容
  - [x] SubTask 2.3: 明确本地模型、训练输出、索引与缓存目录的忽略和准备方式

- [x] Task 3: 去本机化运行配置
  - [x] SubTask 3.1: 将后端配置中的 Ollama 命令、服务地址等默认值整理为可覆盖配置
  - [x] SubTask 3.2: 将前端 API 地址探测和后端 CORS 来源改造成更适合开源部署的可配置模式
  - [x] SubTask 3.3: 调整启动脚本，改为端口占用检测与提示，避免默认强制杀进程

- [x] Task 4: 补齐开源文档与依赖说明
  - [x] SubTask 4.1: 新增项目级 `README.md`，覆盖项目概览、安装、启动、环境变量、可选训练链路和数据准备
  - [x] SubTask 4.2: 新增 `LICENSE` 与 `CONTRIBUTING.md`
  - [x] SubTask 4.3: 补充 `requirements.txt` 与文档中的训练依赖说明，明确哪些依赖是可选增强

- [x] Task 5: 做开源前验证
  - [x] SubTask 5.1: 验证仓库默认状态下不存在真实凭据、运行态样本、原始语料和本地模型权重
  - [x] SubTask 5.2: 验证按 README 的最小步骤可以完成基础启动或至少完成环境准备
  - [x] SubTask 5.3: 复核所有新增文档、配置模板和忽略规则是否与实现一致

# Task Dependencies
- Task 2 depends on Task 1
- Task 3 depends on Task 1
- Task 4 depends on Task 1 and Task 3
- Task 5 depends on Task 2, Task 3, and Task 4
