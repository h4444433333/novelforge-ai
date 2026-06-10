# 多Agent小说创作系统文件夹目录结构设计方案

> Archived design draft: this document records an earlier directory proposal and does not represent the current open-source repository layout.
> The public repository now centers on DashScope-based generation, local style retrieval, and a reduced runtime surface without external-site crawling or bundled local training code.

## 一、整体架构设计原则

本设计方案遵循三大核心原则构建文件夹目录体系，确保每个小说项目的数据既能独立隔离又能高效流转。

**项目隔离原则**是首要保障。每个小说项目都拥有独立的完整目录树，不同项目之间的配置、数据、产出完全不共享，避免相互污染。系统级别的全局配置（如Prompt模板库、Agent参数配置）统一存放在顶层目录，所有项目共享同一套系统配置但各自保留独立的运行数据。

**阶段分层原则**体现在目录按照工作流程的六个阶段进行组织，从市场调研到最终成稿，每一阶段的产出都有明确的归属位置。这种分层设计使得项目进展一目了然，任何阶段的产出都可以快速定位和追溯。

**智能记忆原则**确保RAG向量数据库、知识图谱、上下文状态等“智能记忆“数据与原始文档分离存储。向量数据和图数据存放在专门的存储目录，与可读文本分离，既优化了读取性能，又便于单独备份和维护。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>novel_creation_system/
</span></span><span>├── global_configs/          # 全局系统配置（所有项目共享）
</span><span>├── logs/                   # 系统运行日志
</span><span>├── templates/              # 全局Prompt模板库
</span><span>└── projects/               # 所有小说项目根目录
</span><span>    └── novel_001_赛博修仙传/
</span><span>        ├── .meta/          # 项目元数据
</span><span>        ├── 00_config/      # 项目级配置
</span><span>        ├── 01_knowledge_base/  # 智能知识库（RAG+图谱）
</span><span>        ├── 02_runtime_state/   # 运行时状态（进度+上下文）
</span><span>        ├── 03_workflow/    # 工作流程产出（六大阶段）
</span><span>        └── 04_dist/        # 最终交付物
</span><span></span></code></pre></div></div></div></div></pre>

## 二、顶层目录结构

### 2.1 全局配置目录（global_configs）

全局配置目录存放所有小说项目共享的系统级配置，包括Agent的基础参数、通用Prompt模板、系统级敏感词库等。这些配置在系统初始化时加载一次，所有项目运行时引用同一份配置，确保系统行为的一致性。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>global_configs/
</span></span><span>├── agent_configs/          # Agent参数配置
</span><span>│   ├── market_researcher.yaml    # 市场调研Agent配置
</span><span>│   ├── showrunner.yaml           # 总策划Agent配置
</span><span>│   ├── plot_architect.yaml      # 剧情架构Agent配置
</span><span>│   ├── lead_writer.yaml         # 主笔Agent配置
</span><span>│   ├── compliance_auditor.yaml   # 考据合规Agent配置
</span><span>│   └── final_editor.yaml        # 最终审核Agent配置
</span><span>├── sensitive_words/        # 全局敏感词库
</span><span>│   ├── political.yaml           # 政治敏感词
</span><span>│   ├── religious.yaml           # 民族宗教词
</span><span>│   ├── violence.yaml            # 暴力描写词
</span><span>│   └── adult.yaml               # 色情低俗词
</span><span>├── model_configs/          # 模型配置
</span><span>│   ├── primary_model.yaml       # 主力模型配置（Ollama）
</span><span>│   ├── fallback_model.yaml      # 备用模型配置
</span><span>│   └── api_endpoints.yaml       # 云端API端点配置
</span><span>└── system_prompts/         # 系统级Prompt
</span><span>    ├── system_role.yaml         # Agent角色定义
</span><span>    ├── quality_checklist.yaml   # 质量检查清单
</span><span>    └── output_format.yaml       # 输出格式规范
</span><span></span></code></pre></div></div></div></div></pre>

### 2.2 日志目录（logs）

日志目录记录系统运行过程中的各类信息，便于问题排查和性能优化。日志按照日期分割存储，单个日志文件过大时自动轮转。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>logs/
</span></span><span>├── 2025/                    # 按年份组织
</span><span>│   ├── 03/                  # 按月份组织
</span><span>│   │   ├── 2025-03-01.log  # 日常运行日志
</span><span>│   │   ├── 2025-03-02.log
</span><span>│   │   └── ...
</span><span>│   └── ...
</span><span>├── error.log               # 错误日志（软链接到最新）
</span><span>├── agent_performance.log   # Agent性能统计
</span><span>└── workflow_trace.log      # 工作流追踪日志
</span><span></span></code></pre></div></div></div></div></pre>

### 2.3 模板目录（templates）

模板目录存放可供项目级配置继承和覆盖的Prompt模板。系统初始化时加载全局模板，项目运行时可以加载全局模板或使用项目级覆盖版本。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>templates/
</span></span><span>├── prompt_templates/       # Prompt模板库
</span><span>│   ├── market_researcher/
</span><span>│   │   ├── trend_analysis.md
</span><span>│   │   └── audience_analysis.md
</span><span>│   ├── showrunner/
</span><span>│   │   ├── world_building.md
</span><span>│   │   ├── character_design.md
</span><span>│   │   └── outline_planning.md
</span><span>│   ├── lead_writer/
</span><span>│   │   ├── scene_expansion.md
</span><span>│   │   └── dialogue_writing.md
</span><span>│   └── ...
</span><span>├── style_presets/          # 写作风格预设库
</span><span>│   ├── 热血战斗.yaml
</span><span>│   ├── 细腻情感.yaml
</span><span>│   ├── 轻松幽默.yaml
</span><span>│   └── 悬疑推理.yaml
</span><span>└── output_schemas/         # 输出格式JSON Schema
</span><span>    ├── market_report.schema.json
</span><span>    ├── character_card.schema.json
</span><span>    └── chapter_beat.schema.json
</span><span></span></code></pre></div></div></div></div></pre>

## 三、项目级目录结构

每个小说项目在 `projects`目录下拥有独立的文件夹，文件夹命名采用 `novel_{序号}_{项目名称}`的格式，确保唯一性和可读性。

### 3.1 项目元数据目录（.meta）

项目元数据目录采用隐藏目录形式，存放项目级别的核心管理信息，包括项目标识、创建时间、当前状态、锁文件等。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>novel_001_赛博修仙传/
</span></span><span>.meta/
</span><span>├── project_manifest.json       # 项目清单文件
</span><span>│   {
</span><span>│     "project_id": "novel_001",
</span><span>│     "project_name": "赛博修仙传",
</span><span>│     "created_at": "2025-03-01T10:00:00Z",
</span><span>│     "current_status": "IN_PROGRESS",
</span><span>│     "total_chapters": 120,
</span><span>│     "completed_chapters": 5,
</span><span>│     "target_platform": "起点中文网",
</span><span>│     "target_word_count": 800000
</span><span>│   }
</span><span>├── lockfile.lock              # 并发锁文件（防止多进程冲突）
</span><span>├── version_history.json       # 项目版本历史
</span><span>└── statistics.json            # 项目统计信息（字数、耗时等）
</span><span></span></code></pre></div></div></div></div></pre>

### 3.2 项目配置目录（00_config）

项目配置目录存放该项目特有的配置信息，包括项目专属的Prompt覆盖、Agent参数调整、风格指南等。如果某项配置缺失，系统会自动回退到全局配置。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>00_config/
</span></span><span>├── project_prompts/           # 项目级Prompt覆盖
</span><span>│   ├── showrunner_overrides.yaml   # 总策划Prompt微调
</span><span>│   └── lead_writer_custom.yaml     # 主笔风格自定义
</span><span>├── agent_params/              # 项目级Agent参数
</span><span>│   ├── temperature.yaml       # 温度参数（创意度控制）
</span><span>│   ├── max_tokens.yaml       # 最大token限制
</span><span>│   └── context_window.yaml    # 上下文窗口配置
</span><span>├── style_guide.yaml           # 项目风格指南
</span><span>│   ├── narrative_voice: "第三人称全能视角"
</span><span>│   ├── language_level: "通俗易懂但不小白"
</span><span>│   ├── chapter_length: 3000-4000
</span><span>│   └── prohibited_elements:
</span><span>│       - "过度使用网络用语"
</span><span>│       - "主角圣母心"
</span><span>└── target_requirements.yaml   # 目标平台要求
</span><span>    ├── platform: "起点中文网"
</span><span>    ├── compliance_rules: []   # 平台特有规则
</span><span>    └── forbidden_topics: []    # 平台禁止话题
</span><span></span></code></pre></div></div></div></div></pre>

### 3.3 知识库目录（01_knowledge_base）

知识库目录是系统的“长期记忆“核心，包含RAG向量数据库、知识图谱数据、原始文档、章节摘要等。所有需要检索的知识都存放在此目录下，是智能问答和上下文继承的数据基础。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>01_knowledge_base/
</span></span><span>├── source_documents/          # 原始参考资料（用户上传）
</span><span>│   ├── 参考书籍/
</span><span>│   │   ├── 修仙世界观参考.pdf
</span><span>│   │   └── 战斗描写技巧.md
</span><span>│   ├── 背景资料/
</span><span>│   │   ├── 赛博朋克设定集.md
</span><span>│   │   └── 武器装备图鉴.md
</span><span>│   └── 市场需求/
</span><span>│       └── 用户调研报告.docx
</span><span>│
</span><span>├── vector_store/              # ChromaDB向量数据库
</span><span>│   ├── collections/           # 向量集合
</span><span>│   │   ├── character_cards/  # 角色卡向量
</span><span>│   │   │   ├── metadata.json
</span><span>│   │   │   └── chroma.sqlite3
</span><span>│   │   ├── world_settings/   # 世界观设定向量
</span><span>│   │   │   ├── metadata.json
</span><span>│   │   │   └── chroma.sqlite3
</span><span>│   │   └── chapter_summaries/ # 章节摘要向量
</span><span>│   │       ├── metadata.json
</span><span>│   │       └── chroma.sqlite3
</span><span>│   └── indices/               # 索引文件
</span><span>│
</span><span>├── graph_store/               # Neo4j图数据库数据
</span><span>│   ├── entities/              # 实体数据（JSONL格式）
</span><span>│   │   ├── characters.jsonl   # 角色实体
</span><span>│   │   ├── locations.jsonl    # 地点实体
</span><span>│   │   ├── items.jsonl       # 物品实体
</span><span>│   │   └── events.jsonl      # 事件实体
</span><span>│   ├── relations/            # 关系数据（JSONL格式）
</span><span>│   │   └── all_relations.jsonl
</span><span>│   ├── snapshots/            # 图谱快照（定期备份）
</span><span>│   │   ├── snapshot_2025-03-01.json
</span><span>│   │   └── snapshot_2025-03-05.json
</span><span>│   └── graph_config.yaml     # 图数据库配置
</span><span>│
</span><span>├── summaries/                # 章节摘要
</span><span>│   ├── story_so_far.md       # 截至目前的整体故事摘要
</span><span>│   ├── chapter_001_summary.md
</span><span>│   ├── chapter_002_summary.md
</span><span>│   └── ...
</span><span>│
</span><span>└── knowledge_config.yaml     # 知识库配置
</span><span>    ├── embedding_model: "bge-m3"
</span><span>    ├── chunk_size: 512
</span><span>    └── retrieval_top_k: 5
</span><span></span></code></pre></div></div></div></div></pre>

 **实体数据JSONL格式示例** ：

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary">jsonl</span></div></div><div class="code-block relative line-break-enable"><pre><code class="language-jsonl"><span><span>{"entity_id": "char_001", "type": "character", "name": "叶天", "alias": ["叶小凡"], "properties": {"age": 25, "status": "alive", "location": "青云山巅", "cultivation_level": "金丹中期"}, "first_appearance": "ch001"}
</span></span><span>{"entity_id": "loc_001", "type": "location", "name": "青云山", "properties": {"region": "中州", "type": "宗派驻地", "description": "青云宗山门所在地"}}
</span><span>{"entity_id": "item_001", "type": "item", "name": "青锋剑", "properties": {"type": "灵器", "owner": "char_001", "abilities": ["锋利", "聚灵"]}}
</span><span></span></code></pre></div></div></div></div></pre>

### 3.4 运行时状态目录（02_runtime_state）

运行时状态目录存放与当前项目进度和上下文相关的“短期记忆“数据，包括叙事栈、待办事项、进度追踪等。这些数据随着章节创作动态更新，是确保创作连续性的关键。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>02_runtime_state/
</span></span><span>├── narrative_stack/          # 叙事栈（上下文栈）
</span><span>│   ├── current_state.json    # 当前故事状态快照
</span><span>│   │   {
</span><span>│   │     "chapter_id": "ch005",
</span><span>│   │     "location": "青云山巅",
</span><span>│   │     "time_of_day": "深夜",
</span><span>│   │     "weather": "暴雨",
</span><span>│   │     "active_characters": ["叶天", "反派甲"],
</span><span>│   │     "ongoing_conflict": "叶天突破境界的关键时刻",
</span><span>│   │     "emotional_tone": "紧张激烈"
</span><span>│   │   }
</span><span>│   ├── stack_history/        # 栈历史（用于回滚）
</span><span>│   │   ├── ch001_state.json
</span><span>│   │   ├── ch002_state.json
</span><span>│   │   └── ...
</span><span>│   └── context_window.json   # 当前上下文窗口配置
</span><span>│
</span><span>├── todo_list/                # 待办事项队列
</span><span>│   ├── pending_todos.json   # 待处理的Todo
</span><span>│   │   [
</span><span>│   │     {
</span><span>│   │       "todo_id": "td_501",
</span><span>│   │       "type": "PLOT_THREAD",
</span><span>│   │       "description": "解释天机镜发光的原因",
</span><span>│   │       "origin_chapter": "ch003",
</span><span>│   │       "status": "OPEN",
</span><span>│   │       "priority": "HIGH",
</span><span>│   │       "suggested_chapter": "ch007"
</span><span>│   │     }
</span><span>│   │   ]
</span><span>│   ├── in_progress_todos.json   # 进行中的Todo
</span><span>│   └── resolved_todos.json     # 已解决的Todo
</span><span>│
</span><span>├── progress_tracker/          # 进度追踪
</span><span>│   ├── gantt_data.json      # 甘特图数据
</span><span>│   ├── chapter_status.json  # 各章节状态
</span><span>│   │   {
</span><span>│   │     "ch001": {"status": "COMPLETED", "word_count": 3500},
</span><span>│   │     "ch002": {"status": "COMPLETED", "word_count": 3200},
</span><span>│   │     "ch003": {"status": "COMPLETED", "word_count": 3800},
</span><span>│   │     "ch004": {"status": "COMPLETED", "word_count": 3100},
</span><span>│   │     "ch005": {"status": "FINAL_REVIEW", "word_count": 3450},
</span><span>│   │     "ch006": {"status": "WRITING", "word_count": 1200},
</span><span>│   │     "ch007": {"status": "PENDING"}
</span><span>│   │   }
</span><span>│   └── timeline.json        # 时间线数据
</span><span>│
</span><span>└── checkpoint/               # 检查点（用于故障恢复）
</span><span>    ├── latest.json          # 最新检查点
</span><span>    └── archives/             # 历史检查点
</span><span>        ├── checkpoint_2025-03-01.json
</span><span>        └── checkpoint_2025-03-02.json
</span><span></span></code></pre></div></div></div></div></pre>

### 3.5 工作流程目录（03_workflow）

工作流程目录是六大Agent产出的核心存储区域，按照工作流程的六个阶段组织，每个阶段对应一个子目录。所有中间产物、审核报告、修改意见等都存放在此目录下。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>03_workflow/
</span></span><span>├── 1_market_research/        # 市场调研阶段
</span><span>│   ├── raw_data/             # 原始搜索数据
</span><span>│   │   ├── search_results_2025-03-01.json
</span><span>│   │   └── scraped_data.json
</span><span>│   ├── analysis/             # 分析结果
</span><span>│   │   ├── competitor_analysis.md
</span><span>│   │   └── trope_analysis.md
</span><span>│   └── final_report/         # 最终调研报告
</span><span>│       └── market_report.json
</span><span>│
</span><span>├── 2_world_design/           # 总策划阶段（世界观设计）
</span><span>│   ├── characters/           # 角色卡片
</span><span>│   │   ├── protagonist.yaml      # 主角卡
</span><span>│   │   ├── antagonist.yaml       # 反派卡
</span><span>│   │   ├── supporting/          # 配角卡
</span><span>│   │   │   ├── mentor.yaml
</span><span>│   │   │   ├── love_interest.yaml
</span><span>│   │   │   └── ...
</span><span>│   │   └── deprecated/          # 已废弃角色
</span><span>│   │       └── old_character_v1.yaml
</span><span>│   │
</span><span>│   ├── locations/            # 地点设定
</span><span>│   │   ├── main_map.yaml       # 主地图
</span><span>│   │   ├── 青云宗.yaml
</span><span>│   │   ├── 天魔域.yaml
</span><span>│   │   └── ...
</span><span>│   │
</span><span>│   ├── world_rules/          # 世界规则设定
</span><span>│   │   ├── cultivation_system.yaml  # 修炼体系
</span><span>│   │   ├── magic_rules.yaml          # 魔法规则
</span><span>│   │   ├── history.yaml              # 历史年表
</span><span>│   │   └── factions.yaml             # 势力设定
</span><span>│   │
</span><span>│   ├── outline_coarse/       # 粗大纲
</span><span>│   │   ├── novel_outline.md      # 全书大纲
</span><span>│   │   └── volume_outlines/      # 分卷大纲
</span><span>│   │       ├── volume_01.yaml
</span><span>│   │       └── volume_02.yaml
</span><span>│   │
</span><span>│   └── project_bible/        # 项目圣经（整合版）
</span><span>│       └── world_bible.yaml
</span><span>│
</span><span>├── 3_story_structure/        # 剧情架构阶段（细纲设计）
</span><span>│   ├── outline_fine/          # 精细大纲
</span><span>│   │   ├── act_01_outline.yaml
</span><span>│   │   ├── act_02_outline.yaml
</span><span>│   │   └── ...
</span><span>│   │
</span><span>│   ├── chapter_beats/        # 章节细纲（Beat Sheet）
</span><span>│   │   ├── ch001_beats.yaml
</span><span>│   │   ├── ch002_beats.yaml
</span><span>│   │   └── ...
</span><span>│   │
</span><span>│   ├── scene_cards/          # 场景卡片
</span><span>│   │   ├── ch001/
</span><span>│   │   │   ├── scene_01.yaml
</span><span>│   │   │   └── scene_02.yaml
</span><span>│   │   ├── ch002/
</span><span>│   │   │   └── ...
</span><span>│   │   └── ...
</span><span>│   │
</span><span>│   └── thread_tracker/       # 伏笔追踪
</span><span>│       ├── active_threads.yaml   # 进行中的伏笔
</span><span>│       └── resolved_threads.yaml # 已回收的伏笔
</span><span>│
</span><span>├── 4_drafting/               # 主笔撰写阶段
</span><span>│   ├── chapters/             # 章节正文
</span><span>│   │   ├── ch001/
</span><span>│   │   │   ├── ch001_raw_v01.md      # 初稿v1
</span><span>│   │   │   ├── ch001_revised_v02.md   # 修订稿v2
</span><span>│   │   │   ├── ch001_final.md        # 最终稿
</span><span>│   │   │   └── metadata.yaml          # 元数据
</span><span>│   │   ├── ch002/
</span><span>│   │   │   └── ...
</span><span>│   │   └── ...
</span><span>│   │
</span><span>│   ├── in_progress/          # 正在撰写的内容
</span><span>│   │   └── current_draft.md
</span><span>│   │
</span><span>│   ├── placeholders/         # 待填充的占位符
</span><span>│   │   └── placeholder_tracker.yaml
</span><span>│   │
</span><span>│   └── style_samples/       # 风格样例参考
</span><span>│       └── sample_passages.md
</span><span>│
</span><span>├── 5_auditing/               # 考据合规阶段
</span><span>│   ├── fact_check/          # 事实核查报告
</span><span>│   │   ├── ch001_fact_check.json
</span><span>│   │   ├── ch002_fact_check.json
</span><span>│   │   └── ...
</span><span>│   │
</span><span>│   ├── compliance/          # 合规审查报告
</span><span>│   │   ├── ch001_compliance.json
</span><span>│   │   ├── ch002_compliance.json
</span><span>│   │   └── ...
</span><span>│   │
</span><span>│   ├── consistency/         # 一致性检查报告
</span><span>│   │   ├── ch001_consistency.json
</span><span>│   │   └── ...
</span><span>│   │
</span><span>│   ├── revision_requests/   # 修改要求
</span><span>│   │   ├── ch001_revisions.yaml
</span><span>│   │   └── ...
</span><span>│   │
</span><span>│   └── logs/                # 审核过程日志
</span><span>│       └── audit_log.yaml
</span><span>│
</span><span>└── 6_polishing/              # 最终审核阶段
</span><span>    ├── chapter_reviews/     # 终审报告
</span><span>    │   ├── ch001_review.json
</span><span>    │   ├── ch002_review.json
</span><span>    │   └── ...
</span><span>    │
</span><span>    ├── corrections/          # 校对修改记录
</span><span>    │   ├── ch001_corrections.yaml
</span><span>    │   └── ...
</span><span>    │
</span><span>    ├── manuscript/          # 定稿章节（最终可发布版）
</span><span>    │   ├── ch001_final.md
</span><span>    │   ├── ch002_final.md
</span><span>    │   └── ...
</span><span>    │
</span><span>    └── quality_score/       # 质量评分
</span><span>        └── chapter_scores.json
</span><span></span></code></pre></div></div></div></div></pre>

### 3.6 交付物目录（04_dist）

交付物目录存放项目完成后的最终产出物，包括完整小说文稿、各平台发布格式、辅助文件等。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>04_dist/
</span></span><span>├── manuscript/               # 完整书稿
</span><span>│   ├── complete_novel.md    # 完整小说（单文件）
</span><span>│   ├── chapter_list.yaml    # 章节目录
</span><span>│   └── metadata.yaml        # 书稿元信息
</span><span>│
</span><span>├── by_chapters/             # 分章节交付
</span><span>│   ├── ch001_final.md
</span><span>│   ├── ch002_final.md
</span><span>│   └── ...
</span><span>│
</span><span>├── formats/                 # 多格式输出
</span><span>│   ├── epub/               # EPUB格式
</span><span>│   │   ├── cover.jpg
</span><span>│   │   └── novel.epub
</span><span>│   │
</span><span>│   ├── pdf/                 # PDF格式
</span><span>│   │   ├── full_manuscript.pdf
</span><span>│   │   └── sample_chapters.pdf
</span><span>│   │
</span><span>│   ├── txt/                # 纯文本格式
</span><span>│   │   └── novel_plain_text.txt
</span><span>│   │
</span><span>│   └── json/               # JSON格式（程序接口用）
</span><span>│       └── novel_structured.json
</span><span>│
</span><span>├── platform_packages/       # 平台发布包
</span><span>│   ├── qidian/             # 起点发布包
</span><span>│   │   ├── chapters/
</span><span>│   │   └── metadata.json
</span><span>│   │
</span><span>│   ├── jinjinyue/          # 晋江发布包
</span><span>│   │   └── ...
</span><span>│   │
</span><span>│   └── fanqie/             # 番茄发布包
</span><span>│       └── ...
</span><span>│
</span><span>└── documentation/           # 项目文档
</span><span>    ├──创作说明.md
</span><span>    ├──角色图谱.html         # 可视化关系图
</span><span>    ├──世界地图.html          # 可视化地图
</span><span>    └──发布记录.md
</span><span></span></code></pre></div></div></div></div></pre>

## 四、文件命名规范

### 4.1 命名基本原则

所有文件命名遵循以下基本原则：采用英文字母、数字、下划线的组合，避免使用中文、空格和特殊字符；所有字母采用小写，多个单词之间用下划线分隔；文件名应具有描述性，能够从名称推断出文件内容；同一个类型的文件采用统一的命名模式，便于程序解析和检索。

### 4.2 章节文件命名规范

章节相关的文件采用统一的命名模式，包含章节编号、版本号、时间戳等关键信息。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span># 章节正文文件
</span></span><span>ch{编号}_{标题拼音}_v{版本号}_{日期}.md
</span><span>
</span><span>示例：
</span><span>ch001_cigu_xianjing_v01_20250301.md
</span><span>ch001_cigu_xianjing_v02_20250302.md   # 第二版
</span><span>ch001_cigu_xianjing_v03_20250303_final.md   # 最终版
</span><span>
</span><span># 章节元数据文件
</span><span>ch{编号}_metadata.yaml
</span><span>
</span><span>示例：
</span><span>ch001_metadata.yaml
</span><span></span></code></pre></div></div></div></div></pre>

### 4.3 配置类文件命名规范

配置文件采用 `{类型}_{名称}_{版本}.yaml`的命名模式。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span># 角色卡片
</span></span><span>char_{角色拼音}_{版本}.yaml
</span><span>
</span><span>示例：
</span><span>char_ye_tian_v01.yaml
</span><span>char_ye_tian_v02.yaml
</span><span>
</span><span># 地点设定
</span><span>loc_{地点拼音}_{版本}.yaml
</span><span>
</span><span>示例：
</span><span>loc_qingyun_shan_v01.yaml
</span><span></span></code></pre></div></div></div></div></pre>

### 4.4 报告类文件命名规范

各类审查报告和审核文件采用 `{类型}_{章节编号}_{报告类型}_{日期}.json`的命名模式。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span># 事实核查报告
</span></span><span>fact_check_ch{编号}_{日期}.json
</span><span>
</span><span>示例：
</span><span>fact_check_ch001_20250301.json
</span><span>
</span><span># 合规审查报告
</span><span>compliance_ch{编号}_{日期}.json
</span><span>
</span><span>示例：
</span><span>compliance_ch001_20250301.json
</span><span></span></code></pre></div></div></div></div></pre>

### 4.5 版本号管理规则

版本号采用整数递增的方式管理，版本号越大表示越新。特殊版本采用以下约定：`_v01`、`_v02`等表示普通迭代版本；`_draft`表示草稿版本；`_final`表示最终版本；`_approved`表示已通过审核的版本。

## 五、数据流转与目录关系

### 5.1 章节创作完整数据流

以下展示单个章节从策划到完成的完整数据流转路径，以及每个阶段涉及的文件操作。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>┌─────────────────────────────────────────────────────────────────────────────┐
</span></span><span>│                           章节创作数据流转图                                  │
</span><span>└─────────────────────────────────────────────────────────────────────────────┘
</span><span>
</span><span>【阶段一：细纲生成】
</span><span>────────────────────────────────────────────────────────────────────────────
</span><span>输入来源：
</span><span>  - 02_runtime_state/narrative_stack/current_state.json  (当前故事状态)
</span><span>  - 02_runtime_state/todo_list/pending_todos.json       (待办事项)
</span><span>  - 03_workflow/2_world_design/outline_coarse/          (全书大纲)
</span><span>  - 03_workflow/3_story_structure/chapter_beats/        (前章细纲)
</span><span>  
</span><span>输出目标：
</span><span>  - 03_workflow/3_story_structure/chapter_beats/ch003_beats.yaml  (本章细纲)
</span><span>  - 02_runtime_state/todo_list/in_progress_todos.json              (更新Todo状态)
</span><span>
</span><span>【阶段二：正文撰写】
</span><span>────────────────────────────────────────────────────────────────────────────
</span><span>输入来源：
</span><span>  - 03_workflow/3_story_structure/chapter_beats/ch003_beats.yaml  (本章细纲)
</span><span>  - 01_knowledge_base/summaries/ch002_summary.md                  (前章摘要)
</span><span>  - 01_knowledge_base/vector_store/character_cards/               (角色卡)
</span><span>  - 00_config/style_guide.yaml                                    (风格指南)
</span><span>  
</span><span>输出目标：
</span><span>  - 03_workflow/4_drafting/chapters/ch003/ch003_raw_v01.md        (初稿)
</span><span>
</span><span>【阶段三：逻辑校验】
</span><span>────────────────────────────────────────────────────────────────────────────
</span><span>输入来源：
</span><span>  - 03_workflow/4_drafting/chapters/ch003/ch003_raw_v01.md        (初稿)
</span><span>  - 01_knowledge_base/graph_store/entities/characters.jsonl      (角色状态)
</span><span>  - 01_knowledge_base/graph_store/relations/                     (关系数据)
</span><span>  
</span><span>输出目标：
</span><span>  - 03_workflow/5_auditing/consistency/ch003_consistency.json    (一致性报告)
</span><span>  - 03_workflow/5_auditing/revision_requests/ch003_revisions.yaml (修改要求)
</span><span>
</span><span>【阶段四：合规审查】
</span><span>────────────────────────────────────────────────────────────────────────────
</span><span>输入来源：
</span><span>  - 03_workflow/4_drafting/chapters/ch003/ch003_raw_v01.md        (初稿)
</span><span>  - 00_config/sensitive_words/                                    (敏感词库)
</span><span>  
</span><span>输出目标：
</span><span>  - 03_workflow/5_auditing/fact_check/ch003_fact_check.json      (事实核查)
</span><span>  - 03_workflow/5_auditing/compliance/ch003_compliance.json      (合规报告)
</span><span>
</span><span>【阶段五：终审润色】
</span><span>────────────────────────────────────────────────────────────────────────────
</span><span>输入来源：
</span><span>  - 03_workflow/4_drafting/chapters/ch003/ch003_raw_v01.md        (初稿)
</span><span>  - 03_workflow/5_auditing/                                       (审核意见)
</span><span>  
</span><span>输出目标：
</span><span>  - 03_workflow/6_polishing/manuscript/ch003_final.md             (定稿)
</span><span>  - 03_workflow/6_polishing/chapter_reviews/ch003_review.json    (终审报告)
</span><span>
</span><span>【阶段六：知识更新】
</span><span>────────────────────────────────────────────────────────────────────────────
</span><span>输入来源：
</span><span>  - 03_workflow/6_polishing/manuscript/ch003_final.md            (定稿)
</span><span>  
</span><span>输出目标：
</span><span>  - 01_knowledge_base/graph_store/entities/characters.jsonl       (更新角色状态)
</span><span>  - 01_knowledge_base/graph_store/relations/all_relations.jsonl   (新增关系)
</span><span>  - 01_knowledge_base/summaries/ch003_summary.md                 (本章摘要)
</span><span>  - 02_runtime_state/narrative_stack/current_state.json           (更新故事状态)
</span><span>  - 02_runtime_state/todo_list/pending_todos.json                 (生成新Todo)
</span><span>  - 02_runtime_state/progress_tracker/chapter_status.json         (更新进度)
</span><span></span></code></pre></div></div></div></div></pre>

### 5.2 核心数据依赖关系

以下表格展示各目录之间的核心依赖关系，便于理解系统架构和数据流转。

| 读取目录          | 写入目录          | 依赖说明                           |
| ----------------- | ----------------- | ---------------------------------- |
| 02_runtime_state  | 03_workflow       | 运行时状态为Agent提供上下文信息    |
| 01_knowledge_base | 02_runtime_state  | 知识库提供信息，运行时状态记录变化 |
| 00_config         | 01_knowledge_base | 配置决定知识库的构建方式           |
| 03_workflow       | 01_knowledge_base | 工作流产出更新知识库               |
| 03_workflow       | 04_dist           | 工作流最终产出汇聚成分发物         |

### 5.3 备份与恢复策略

为确保数据安全，系统实施多层级的备份策略。**实时备份**方面，每次文件写入时同步更新向量数据库，确保检索结果最新。**增量备份**方面，每天凌晨执行增量备份，仅备份当日变更的文件。**完整备份**方面，每周执行一次完整备份，压缩后存储到归档目录。**版本快照**方面，每个章节完成关键阶段时创建快照，支持任意时间点的回滚。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>backup/
</span></span><span>├── incremental/              # 增量备份
</span><span>│   ├── 2025-03-01/
</span><span>│   ├── 2025-03-02/
</span><span>│   └── ...
</span><span>│
</span><span>├── full/                    # 完整备份
</span><span>│   ├── novel_001_2025-03-01.tar.gz
</span><span>│   ├── novel_001_2025-03-08.tar.gz
</span><span>│   └── ...
</span><span>│
</span><span>├── snapshots/               # 关键节点快照
</span><span>│   ├── ch001_completed/
</span><span>│   │   └── snapshot_2025-03-01.tar.gz
</span><span>│   └── ...
</span><span>│
</span><span>└── restore_log.md           # 恢复操作日志
</span><span></span></code></pre></div></div></div></div></pre>

## 六、目录使用最佳实践

### 6.1 项目初始化流程

新项目启动时，系统自动创建完整的目录结构。初始化流程如下：创建项目文件夹；在。meta目录中创建项目清单文件；复制全局配置到00_config目录作为项目级配置基础；初始化向量数据库和图数据库连接；创建运行时状态文件的初始版本；设置项目状态为“待启动”。

### 6.2 章节创作标准流程

标准章节创作遵循以下目录操作流程：

第一步， **准备阶段** 。从02_runtime_state读取当前状态和待办事项；从01_knowledge_base检索相关背景信息。

第二步， **创作阶段** 。在03_workflow/4_drafting/in_progress/创建草稿文件；完成后移动到对应章节子目录并编号。

第三步， **审核阶段** 。在03_workflow/5_auditing对应子目录创建审核报告；根据审核意见决定是否需要返回创作阶段修改。

第四步， **归档阶段** 。将定稿移动到03_workflow/6_polishing/manuscript/；更新01_knowledge_base中的各类知识数据；更新02_runtime_state中的运行时状态。

### 6.3 数据清理策略

随着项目进展，部分数据可能需要清理以释放空间。**临时文件清理**方面，in_progress目录中的临时文件在章节完成后自动清除。**历史版本清理**方面，超过三个版本的草稿文件可以归档到history子目录。**向量数据优化**方面，定期执行向量数据库的压缩和优化，提升检索效率。

本设计方案为多Agent小说创作系统提供了完整的数据组织框架，每个文件夹的用途和数据流转关系都已明确定义。这套目录结构既满足了当前六大Agent的协作需求，也为未来的功能扩展预留了充足的空间。
