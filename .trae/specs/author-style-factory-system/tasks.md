# Tasks
- [x] Task 1: 构建作者模板库基础数据与Schema
  - [x] SubTask 1.1: 定义 `AuthorProfile` 数据结构与校验规则（含 `temperature_strategy`、`style_dna`、质量阈值）。
  - [x] SubTask 1.2: 设计“索引 + 分文件”模板存储结构（`authors/index.json` + `authors/profiles/*.json`）。
  - [x] SubTask 1.3: 填充首批丰富模板（覆盖多种主流风格原型，按单模板文件存储）。
  - [x] SubTask 1.4: 在后端实现模板索引加载、按 `template_id` 单模板读取与按版本读取能力。

- [x] Task 2: 实现作者模板工厂 Skill 产物接入
  - [x] SubTask 2.1: 设计 Skill 目录与触发说明（仅加载索引，详情按需读取）。
  - [x] SubTask 2.2: 定义 Skill 产物格式与落盘规则（单模板JSON+索引增量更新+校验报告）。
  - [x] SubTask 2.3: 增加模板导入/更新流程（新增、覆盖、版本提升，禁止全库重写）。
  - [x] SubTask 2.4: 增加模板合规校验（字段完整、区间合法、权重归一）。

- [x] Task 3: 创建小说支持手动选作者与自动选作者
  - [x] SubTask 3.1: 新增作者列表与详情接口（支持下拉与信息面板）。
  - [x] SubTask 3.2: 新增自动推荐接口（基于题材、标签、简介生成top候选）。
  - [x] SubTask 3.3: 扩展创建小说接口与模型字段，保存 `author_profile_id` 与选择来源。
  - [x] SubTask 3.4: 前端创建页加入下拉选择与自动匹配交互。

- [x] Task 4: 接入模板温度策略与写作链路
  - [x] SubTask 4.1: 写作各阶段读取模板 `temperature_strategy` 并覆盖默认值。
  - [x] SubTask 4.2: 缺失项回退默认温度并执行边界钳制。
  - [x] SubTask 4.3: 记录每阶段生效温度来源（模板/默认）用于排障。

- [x] Task 5: 实现风格量化评分与LLM悬念评分
  - [x] SubTask 5.1: 实现节奏/手法/文字三维评分器（区间+容差）。
  - [x] SubTask 5.2: 实现LLM悬念分析器（结构化结果+证据片段+评分）。
  - [x] SubTask 5.3: 将评分结果接入审核反馈与可观测输出（默认提示级）。

- [x] Task 6: 实现收敛保护与回滚策略
  - [x] SubTask 6.1: 固定“逻辑优先、风格后置”的门控顺序。
  - [x] SubTask 6.2: 风格修订后强制逻辑回归校验，失败自动回滚。
  - [x] SubTask 6.3: 限制风格修订轮次与预算，避免引入收敛震荡。

- [x] Task 7: 验证与回归
  - [x] SubTask 7.1: 增加单测覆盖模板解析、自动匹配、评分与回滚路径。
  - [x] SubTask 7.2: 增加单测覆盖“按需读取单模板”与“Skill增量更新索引”。
  - [x] SubTask 7.3: 增加集成验证：创建页手选/自动选作者 -> 写作 -> 审核输出。
  - [x] SubTask 7.4: 运行全量测试并修复回归问题。

# Task Dependencies
- Task 2 depends on Task 1
- Task 3 depends on Task 1
- Task 4 depends on Task 3
- Task 5 depends on Task 1 and Task 4
- Task 6 depends on Task 5
- Task 7 depends on Task 2, Task 3, Task 4, Task 5, Task 6
