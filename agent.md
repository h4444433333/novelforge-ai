# 多Agent小说创作系统执行层具体实现方案

> Archived design draft: this document records an earlier architecture exploration and does not describe the current open-source implementation.
> Current public runtime uses DashScope as the active model provider, does not include external-site crawling, and no longer ships the local LoRA training pipeline.

## 一、工具链整体设计原则

本方案遵循“本地优先、开源为主、免费替代“的核心原则，构建一套稳定可靠且成本可控的工具链体系。在大模型推理层面，以本地部署的Ollama为主选方案，配合免费额度的云端API作为备选；在信息获取层面，以公开搜索接口和用户本地整理的数据为主，拒绝对商业API的依赖；在文本处理层面，采用开源的NLP工具链，实现分词、纠错、语法检查等基础功能。

整体工具栈分为四个层级：模型层负责内容生成和推理，包含Ollama（本地）、HuggingFace Inference（免费额度）、Gemini Free Tier（免费额度）；搜索层负责信息采集，包含DuckDuckGo Search、本地参考文本、Wikipedia API；存储层负责数据持久化，包含ChromaDB（向量存储）、SQLite（结构化数据）、Markdown文件（文档存储）；处理层负责文本加工，包含jieba（中文分词）、LanguageTool（语法检查）、正则表达式（模式匹配）。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary"></span></div></div><div class="code-block relative line-break-enable"><pre><code><span><span>┌─────────────────────────────────────────────────────────────────────────────┐
</span></span><span>│                              模型层 (Model Layer)                            │
</span><span>│  ┌──────────────────┐  ┌──────────────────┐  ┌─────────────────────────┐ │
</span><span>│  │ Ollama (本地)    │  │ HuggingFace     │  │ Gemini Free Tier        │ │
</span><span>│  │ Llama3/Mistral  │  │ Inference API    │  │ (备用)                  │ │
</span><span>│  └──────────────────┘  └──────────────────┘  └─────────────────────────┘ │
</span><span>└─────────────────────────────────────────────────────────────────────────────┘
</span><span>                                      │
</span><span>                                      ▼
</span><span>┌─────────────────────────────────────────────────────────────────────────────┐
</span><span>│                              搜索层 (Search Layer)                          │
</span><span>│  ┌──────────────────┐  ┌──────────────────┐  ┌─────────────────────────┐ │
</span><span>│  │ DuckDuckGo Search│  │ Local Reference  │  │ Wikipedia API           │ │
</span><span>│  │ (无需API Key)    │  │ Texts            │  │ (免费)                  │ │
</span><span>│  └──────────────────┘  └──────────────────┘  └─────────────────────────┘ │
</span><span>└─────────────────────────────────────────────────────────────────────────────┘
</span><span>                                      │
</span><span>                                      ▼
</span><span>┌─────────────────────────────────────────────────────────────────────────────┐
</span><span>│                              存储层 (Storage Layer)                          │
</span><span>│  ┌──────────────────┐  ┌──────────────────┐  ┌─────────────────────────┐ │
</span><span>│  │ ChromaDB         │  │ SQLite          │  │ Markdown Files         │ │
</span><span>│  │ (向量数据库)      │  │ (关系数据)       │  │ (文档存储)             │ │
</span><span>│  └──────────────────┘  └──────────────────┘  └─────────────────────────┘ │
</span><span>└─────────────────────────────────────────────────────────────────────────────┘
</span><span>                                      │
</span><span>                                      ▼
</span><span>┌─────────────────────────────────────────────────────────────────────────────┐
</span><span>│                              处理层 (Processing Layer)                       │
</span><span>│  ┌──────────────────┐  ┌──────────────────┐  ┌─────────────────────────┐ │
</span><span>│  │ jieba            │  │ LanguageTool     │  │ 正则表达式             │ │
</span><span>│  │ (中文分词)        │  │ (语法检查)        │  │ (模式匹配)             │ │
</span><span>│  └──────────────────┘  └──────────────────┘  └─────────────────────────┘ │
</span><span>└─────────────────────────────────────────────────────────────────────────────┘
</span><span></span></code></pre></div></div></div></div></pre>

---

## 二、市场调研 Agent 具体实现

### 2.1 角色定位与核心任务

市场调研 Agent 承担着整个创作流程的“侦察兵“角色，其核心使命是通过系统化的信息采集和分析，确定当前市场最受欢迎的题材方向，为后续的创作立项提供数据支撑。该 Agent 需要完成三项核心工作：追踪热门题材趋势、分析目标读者画像、识别市场机会与风险。

在工具配置上，本方案选择DuckDuckGo Search作为主力搜索工具，其优势在于无需API Key即可进行搜索请求，完全满足零成本运行的要求。针对风格学习和知识补充，则优先使用用户本地整理的参考文本与公开示例数据，而不是由仓库内置外站抓取能力。数据清洗和关键词提取借助本地运行的LLM完成，避免调用付费的文本分析API。

### 2.2 具体工作流程

市场调研的第一阶段是热点题材扫描。Agent首先调用DuckDuckGo Search执行批量搜索，搜索关键词包括“起点中文网月票榜““晋江文学城金榜““番茄小说热门榜“等，获取当前各平台的主流题材分布。搜索结果会返回标题、简介、标签等基本信息，Agent将这些原始数据保存为结构化的待处理列表。

第二阶段是本地资料整理。针对热门题材与风格分析，Agent只消费用户本地提供的参考文本、公开示例数据和搜索结果摘要，不再承担任何站外页面抓取职责。系统通过结构化整理这些本地资料，提取书籍名称、题材标签、常见爽点和评论关键词等字段，为后续分析建立统一输入格式。

第三阶段是数据分析和报告生成。Agent将收集到的原始数据输入本地LLM进行分析。分析采用结构化Prompt引导，要求模型从海量数据中提炼出关键信息：当前热度最高的五个题材类型、读者关注的核心爽点类型（如“逆袭打脸““甜宠日常““系统加点“等）、需要规避的老旧套路（如“退婚流“已明显审美疲劳）、以及新兴的创新方向。分析结果以JSON格式输出，包含量化指标和定性结论。

### 2.3 Prompt 模板设计

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary">markdown</span></div></div><div class="code-block relative line-break-enable"><pre><code class="language-markdown"><span><span class="token">#</span><span class="token"> 角色定义</span><span>
</span></span><span>你是一名资深的网络文学市场分析师，拥有十年以上的行业研究经验，熟悉各主流平台的读者偏好和内容趋势。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 任务说明</span><span>
</span></span><span>根据提供的搜索结果和榜单数据，分析当前网文市场的热门趋势，并输出一份结构化的市场调研报告。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输入数据</span><span>
</span></span><span>{raw_data}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 分析要求</span><span>
</span></span><span>一、热门题材分析
</span><span><span></span><span class="token">-</span><span> 提取热度最高的前5个题材类型
</span></span><span><span></span><span class="token">-</span><span> 每个题材列出2-3个代表性作品
</span></span><span><span></span><span class="token">-</span><span> 说明每个题材的读者画像特征
</span></span><span>
</span><span>二、爽点关键词提取
</span><span><span></span><span class="token">-</span><span> 从读者评论中提取出现频率最高的爽点词汇
</span></span><span><span></span><span class="token">-</span><span> 分析这些爽点的满足方式（打脸、升级、收获等）
</span></span><span>
</span><span>三、创新方向识别
</span><span><span></span><span class="token">-</span><span> 识别近期开始流行的新设定或新组合
</span></span><span><span></span><span class="token">-</span><span> 分析这些创新点为何能吸引读者
</span></span><span>
</span><span>四、风险预警
</span><span><span></span><span class="token">-</span><span> 列出已经过度饱和的题材类型
</span></span><span><span></span><span class="token">-</span><span> 指出需要规避的敏感话题
</span></span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输出格式</span><span>
</span></span><span>请输出JSON格式的报告，包含以下字段：
</span><span>{
</span><span>  "hot_topics": [{"topic": "题材名", "heat_score": 85, "representative_works": []}],
</span><span>  "key_tropes": [{"trope": "爽点名", "frequency": "高频", "audience": "受众描述"}],
</span><span>  "innovative_directions": [{"direction": "创新方向", "potential": "潜力评估"}],
</span><span>  "risk_warnings": [{"risk": "风险描述", "severity": "高/中/低"}]
</span><span>}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 约束条件</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 只基于提供的实际数据进行推导，不要编造信息
</span></span><span><span></span><span class="token">2.</span><span> 每个结论都需要有数据支撑
</span></span><span><span></span><span class="token">3.</span><span> 保持客观中立的分析立场
</span></span><span></span></code></pre></div></div></div></div></pre>

### 2.4 工具调用清单

| 工具名称                 | 用途               | 成本     | 稳定性评级 |
| ------------------------ | ------------------ | -------- | ---------- |
| DuckDuckGo Search        | 热点话题搜索       | 免费     | ★★★★★ |
| Local Reference Texts    | 本地参考文本分析   | 免费     | ★★★★★ |
| Wikipedia API            | 背景知识查询       | 免费     | ★★★★★ |
| 本地 Ollama (Llama3)     | 数据分析与报告生成 | 本地运行 | ★★★★☆ |

### 2.5 质量控制方法

市场调研的质量控制采用三重校验机制。第一重是数据完整性校验，系统自动检查采集到的数据是否包含缺失字段，如某本书籍缺少类型标签则标记为异常数据。第二重是逻辑一致性校验，分析报告中得出的结论是否与原始数据匹配，如声称某题材热度最高但实际数据不支持，则触发警告。第三重是人工复核环节，调研报告生成后暂停流程，等待用户确认选题方向后再进入下一阶段。

---

## 三、总策划 Agent 具体实现

### 3.1 角色定位与核心任务

总策划 Agent 是整个系统的“大脑”和最高决策者，负责将市场调研的结论转化为可执行的项目蓝图。该 Agent 需要完成五项核心工作：解读市场调研报告、确定题材方向和核心定位、设计完整的世界观体系、规划人物成长弧光、制定全书故事大纲。

在工具配置上，本方案以本地文件系统作为世界观和人设的存储介质，使用Markdown格式保存各类设定文档，便于后续Agent的读取和检索。世界观设计过程中需要频繁调用本地RAG系统，查询历史设定确保内部一致性。大纲生成采用本地LLM配合结构化Prompt，确保输出的格式规范统一。

### 3.2 具体工作流程

总策划工作的第一阶段是项目立项解读。Agent读取市场调研报告的结果，结合用户的具体要求（如指定题材、目标字数、目标平台等），确定项目的核心定位。这一阶段的产出是《立项确认书》，包含题材类型、目标受众、核心卖点、商业预期等要素。

第二阶段是世界观体系构建。根据确定的题材方向，Agent开始构建完整的世界观文档。以玄幻修仙题材为例，需要设计的要素包括：力量等级体系（练气、筑基、金丹、元婴等详细设定）、核心法则（灵气运行规则、功法限制、天劫机制）、主要势力分布（宗门、家族、帝国的格局）、地理环境（大陆划分、重要地点的特征）、历史背景（重大事件的时序表）。每项设定都需要确保内部逻辑自洽，避免出现设定冲突。

第三阶段是人物设计。Agent为核心角色创建详细的人物卡片，包括主角的金手指设定和成长路线、主要配角的性格特征和功能定位、反派势力的动机和行为逻辑。人物设计需要与世界观设定紧密关联，确保角色的能力来源和行为动机都有设定支撑。

第四阶段是大纲规划。Agent采用经典的三幕式结构或“起承转合“框架，将全书故事拆解为若干卷或若干大部分。每个大部分包含若干章节的核心情节点，形成粗略但完整的故事骨架。大纲需要明确标注：主线剧情的推进路径、关键转折点的位置、伏笔埋设的位置、预计的高潮和结局设计。

### 3.3 Prompt 模板设计

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary">markdown</span></div></div><div class="code-block relative line-break-enable"><pre><code class="language-markdown"><span><span class="token">#</span><span class="token"> 角色定义</span><span>
</span></span><span>你是一名顶级的网络文学总策划，擅长构建宏大而自洽的世界观，设计令人印象深刻的人物形象，规划节奏紧凑的剧情主线。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 任务说明</span><span>
</span></span><span>根据以下市场调研结论和项目要求，设计完整的项目蓝图。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输入信息</span><span>
</span></span><span>市场调研结论：{market_report}
</span><span>用户需求：{user_requirements}
</span><span>项目参数：目标字数{target_word_count}字，目标平台{target_platform}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 工作步骤</span><span>
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 第一步：题材定位</span><span>
</span></span><span>基于市场调研结论，选择一个具有市场潜力且符合你创作偏好的题材方向。
</span><span><span></span><span class="token">-</span><span> 确定题材类型（如：赛博修仙、规则怪谈、重生都市等）
</span></span><span><span></span><span class="token">-</span><span> 提炼核心卖点（一句话能吸引读者的亮点）
</span></span><span><span></span><span class="token">-</span><span> 定义目标读者画像
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 第二步：世界观设计</span><span>
</span></span><span>构建完整的世界观体系（选择与你选择的题材匹配的要素）：
</span><span><span></span><span class="token">-</span><span> 力量/能力体系：核心能力来源、等级划分、限制条件
</span></span><span><span></span><span class="token">-</span><span> 法则规则：这个世界的运行规律
</span></span><span><span></span><span class="token">-</span><span> 地理环境：主要区域划分、关键地点
</span></span><span><span></span><span class="token">-</span><span> 势力格局：主要派系、阵营关系
</span></span><span><span></span><span class="token">-</span><span> 历史背景：与主线相关的重大事件
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 第三步：人物设计</span><span>
</span></span><span>设计核心人物阵容：
</span><span><span></span><span class="token">-</span><span> 主角：姓名、性格关键词、核心欲望、金手指/外挂、成长路线
</span></span><span><span></span><span class="token">-</span><span> 女主/男主：性格特点、与主角的关系发展
</span></span><span><span></span><span class="token">-</span><span> 导师/配角：功能定位、关键帮助
</span></span><span><span></span><span class="token">-</span><span> 反派：核心动机、行为逻辑、最终结局
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 第四步：大纲规划</span><span>
</span></span><span>制定全书主线大纲（按卷/部分划分）：
</span><span><span></span><span class="token">-</span><span> 第一卷主题：{主题名称}
</span></span><span><span></span><span class="token">-</span><span> 章节范围：CH1-CH{num}
</span></span><span><span></span><span class="token">-</span><span> 核心事件：{事件列表}
</span></span><span><span></span><span class="token">-</span><span> 预期字数：{字数}
</span></span><span><span></span><span class="token">-</span><span> 本卷结尾钩子：{悬念设计}
</span></span><span><span></span><span class="token">-</span><span> 第二卷主题：{主题名称}
</span></span><span>  ...
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输出格式</span><span>
</span></span><span>请输出Markdown格式的完整文档，包含以下章节：
</span><span><span></span><span class="token">1.</span><span> 项目定位
</span></span><span><span></span><span class="token">2.</span><span> 世界观设定
</span></span><span><span></span><span class="token">3.</span><span> 人物卡
</span></span><span><span></span><span class="token">4.</span><span> 全书大纲
</span></span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 约束条件</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 世界观设定必须逻辑自洽，各设定之间不冲突
</span></span><span><span></span><span class="token">2.</span><span> 人物动机必须有合理的背景支撑
</span></span><span><span></span><span class="token">3.</span><span> 大纲必须覆盖全书主要情节点
</span></span><span><span></span><span class="token">4.</span><span> 每个设定都需要有记忆点，便于后续写作调用
</span></span><span></span></code></pre></div></div></div></div></pre>

### 3.4 工具调用清单

| 工具名称               | 用途         | 成本     | 稳定性评级 |
| ---------------------- | ------------ | -------- | ---------- |
| 本地 Markdown 文件读写 | 设定文档存储 | 免费     | ★★★★★ |
| ChromaDB RAG           | 历史设定检索 | 免费     | ★★★★☆ |
| 本地 Ollama            | 大纲生成     | 本地运行 | ★★★★☆ |
| JSON 解析库            | 数据结构化   | 免费     | ★★★★★ |

### 3.5 质量控制方法

总策划阶段的产出质量直接影响后续所有环节，因此需要设置严格的质量门槛。世界观一致性检查是核心校验项，系统会自动扫描已生成的设定文档，检测是否存在逻辑冲突，如某角色在人物卡中标注为“火系灵根“但在能力描述中使用了“水系法术“，这类冲突会被自动标记。大纲完整性检查确保每个章节都有对应的情节点描述，避免出现“有开头无结尾“的悬案。人设吸引力评估通过Prompt引导LLM对人物设定进行评价，识别可能过于平淡或缺乏记忆点的人物。

---

## 四、剧情架构 Agent 具体实现

### 4.1 角色定位与核心任务

剧情架构 Agent 是衔接规划与创作的关键枢纽，负责将宏观的大纲转化为具体的章节细纲。该 Agent 的核心任务包括：理解总大纲的当前进度、读取前一章节的结尾状态、设计本章的情节节拍、埋设本章的悬念钩子、规划需要回收的伏笔。

在工具配置上，本 Agent 需要频繁调用上下文管理系统，获取叙事栈中的最新状态和待写队列中的待办事项。细纲输出采用结构化的JSON格式，便于后续主笔 Agent 的解析和使用。

### 4.2 具体工作流程

剧情架构工作的第一步是上下文准备。Agent向上下文管理器发送请求，获取以下信息：叙事栈顶的当前故事状态（包括地点、时间、人物位置、核心冲突进展）、待写队列中与当前章节相关的Todo项（如需要回收的伏笔、需要完成的人物转变）、总大纲中当前阶段的情节要点。

第二步是本章目标分析。基于获取的上下文信息，Agent明确本章需要完成的核心任务：承接上一章的结尾、推进主线剧情的某个节点、解决或引入特定的冲突、设计本章的爽点或情绪高潮、为下一章留下悬念。

第三步是细纲设计。Agent为当前章节设计详细的节拍表（Beat Sheet），包含以下要素：本章标题和主题、开篇的场景设定和情绪基调、需要描写的具体场景序列（每个场景的地点、人物、事件）、核心冲突的推进过程、高潮点的设计、结尾的悬念钩子、需要埋设的新伏笔、需要回收的旧伏笔。

第四步是逻辑预检。Agent自行检查设计的细纲是否存在明显问题：与前文设定是否冲突、本章目标是否过于贪多导致无法在单章内完成、悬念设置是否具有足够的吸引力。

### 4.3 Prompt 模板设计

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary">markdown</span></div></div><div class="code-block relative line-break-enable"><pre><code class="language-markdown"><span><span class="token">#</span><span class="token"> 角色定义</span><span>
</span></span><span>你是一名经验丰富的剧情架构师，擅长设计节奏紧凑、悬念迭起的章节细纲。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 任务说明</span><span>
</span></span><span>根据提供的上下文信息和总大纲，设计第{chapter_number}章的详细细纲。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 上下文信息</span><span>
</span></span><span>当前故事状态：{story_state}
</span><span>上一章结尾：{last_chapter_ending}
</span><span>待写队列（需要在本章处理的事项）：{todo_list}
</span><span>总大纲当前进度：{outline_progress}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 工作要求</span><span>
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 一、本章定位</span><span>
</span></span><span><span></span><span class="token">-</span><span> 本章在全书中的位置：{position}
</span></span><span><span></span><span class="token">-</span><span> 本章的核心任务：{core_task}
</span></span><span><span></span><span class="token">-</span><span> 本章需要达成的状态变化：{state_change}
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 二、情节节拍设计</span><span>
</span></span><span>请按以下格式设计本章的节拍：
</span><span>
</span><span><span></span><span class="token">###</span><span class="token"> 节拍1：开篇</span><span>
</span></span><span><span></span><span class="token">-</span><span> 场景：{location}
</span></span><span><span></span><span class="token">-</span><span> 人物：{characters}
</span></span><span><span></span><span class="token">-</span><span> 事件：{event}
</span></span><span><span></span><span class="token">-</span><span> 情绪目标：{emotion}
</span></span><span>
</span><span><span></span><span class="token">###</span><span class="token"> 节拍2：冲突展开</span><span>
</span></span><span>...
</span><span>
</span><span><span></span><span class="token">###</span><span class="token"> 节拍3：高潮点</span><span>
</span></span><span>...
</span><span>
</span><span><span></span><span class="token">###</span><span class="token"> 节拍4：结尾钩子</span><span>
</span></span><span><span></span><span class="token">-</span><span> 悬念设计：{hook}
</span></span><span><span></span><span class="token">-</span><span> 为下一章留下的线索：{thread}
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 三、伏笔管理</span><span>
</span></span><span><span></span><span class="token">-</span><span> 需要在本章回收的伏笔：{threads_to_resolve}
</span></span><span><span></span><span class="token">-</span><span> 需要在本章埋设的新伏笔：{threads_to_set_up}
</span></span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输出格式</span><span>
</span></span><span>请输出JSON格式的细纲：
</span><span>{
</span><span>  "chapter_number": {num},
</span><span>  "chapter_title": "标题",
</span><span>  "theme": "本章主题",
</span><span>  "target_word_count": {count},
</span><span>  "beats": [
</span><span>    {
</span><span>      "beat_number": 1,
</span><span>      "location": "地点",
</span><span>      "characters": ["角色列表"],
</span><span>      "event": "事件描述",
</span><span>      "emotion": "情绪目标"
</span><span>    }
</span><span>  ],
</span><span>  "climax": "高潮点描述",
</span><span>  "hook": "悬念钩子",
</span><span>  "resolve_threads": ["回收的伏笔列表"],
</span><span>  "setup_threads": ["埋设的伏笔列表"]
</span><span>}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 约束条件</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 每个场景必须有具体的时间和地点设定
</span></span><span><span></span><span class="token">2.</span><span> 冲突必须有明确的对立双方
</span></span><span><span></span><span class="token">3.</span><span> 结尾钩子必须足够吸引读者
</span></span><span><span></span><span class="token">4.</span><span> 细纲必须可执行，不能有歧义
</span></span><span></span></code></pre></div></div></div></div></pre>

### 4.4 工具调用清单

| 工具名称         | 用途               | 成本     | 稳定性评级 |
| ---------------- | ------------------ | -------- | ---------- |
| 上下文管理器 API | 获取叙事栈和Todo   | 免费     | ★★★★☆ |
| 本地文件读取     | 获取大纲和前文摘要 | 免费     | ★★★★★ |
| 本地 Ollama      | 细纲生成           | 本地运行 | ★★★★☆ |
| JSON 解析/生成库 | 数据结构化         | 免费     | ★★★★★ |

### 4.5 质量控制方法

剧情架构的质量控制重点关注三个维度。节拍完整性检查确保每个设计的节拍都包含完整的五要素（时间、地点、人物、事件、情绪），缺失任何要素都会触发补充提示。悬念有效性评估通过分析结尾钩子的描述，判断其是否具有足够的吸引力，过于平淡的钩子会被标记为需要强化。伏笔逻辑检查确保埋设的新伏笔与前文设定不冲突，回收的伏笔确实有前文铺垫。

---

## 五、主笔作家 Agent 具体实现

### 5.1 角色定位与核心任务

主笔作家 Agent 是内容产出的核心执行者，负责根据细纲将简略的情节描述扩展为生动的正文。该 Agent 的核心任务包括：将细纲中的每个节拍扩写为具体场景、运用符合人设的语言风格进行对话和描写、控制叙事节奏确保阅读流畅、在指定位置完成伏笔的呈现或埋设。

主笔 Agent 采用“Agent池“的设计理念，系统会根据总策划确定的风格配置，加载不同的角色设定Prompt，实现多样化的文风输出。风格配置库预先定义了多种写作风格的参数，包括：热血战斗风、细腻情感风、轻松幽默风、严肃沉重风、悬疑推理风等。

### 5.2 具体工作流程

主笔工作的第一步是素材准备。Agent读取当前章节的细纲、相关的角色卡和世界观设定、本章需要使用的专有词汇和术语解释、写作风格配置参数。如果上一章有需要特别注意的延续事项，也会在此阶段读取。

第二步是场景扩写。Agent按照细纲的节拍顺序，依次将每个节拍扩写为500至1000字的场景描写。扩写过程中需要特别注意：运用“展示而非陈述“的原则，通过动作、语言、环境描写传达信息而非直接说明；对话要符合人物的性格和说话习惯；情感场景需要营造足够的氛围；打斗场景需要清晰的动作描写和节奏感。

第三步是场景拼接与过渡。将各个场景的扩写内容拼接成完整的章节，确保场景之间的过渡自然流畅。添加必要的过渡性描写，使情节推进不显突兀。

第四步是自我校对。Agent对完成的初稿进行初步检查：是否存在明显的逻辑漏洞、是否完成了细纲要求的所有情节点、是否存在错别字和语病、伏笔的呈现是否自然。

第五步是输出定稿。通过格式校验后，输出结构化的章节内容，包含正文、章节标题、元数据等信息。

### 5.3 Prompt 模板设计

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary">markdown</span></div></div><div class="code-block relative line-break-enable"><pre><code class="language-markdown"><span><span class="token">#</span><span class="token"> 角色定义</span><span>
</span></span><span>你是一名文笔极佳的畅销小说作家，擅长{style_description}。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 风格配置</span><span>
</span></span><span>{style_config}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 任务说明</span><span>
</span></span><span>根据提供的细纲和设定，撰写小说第{chapter_number}章的正文。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输入信息</span><span>
</span></span><span>本章细纲：{beat_sheet}
</span><span>相关角色设定：{character_cards}
</span><span>世界观背景：{world_setting}
</span><span>本章写作重点：{writing_focus}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 写作要求</span><span>
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 一、叙事原则</span><span>
</span></span><span><span></span><span class="token">1.</span><span> Show, Don't Tell：不要直接陈述角色的情感或状态，通过动作、语言、环境等外在表现来传达
</span></span><span><span></span><span class="token">2.</span><span> 对话要符合人物性格：每个人物的说话方式要有辨识度
</span></span><span><span></span><span class="token">3.</span><span> 场景要有画面感：调动读者的视觉、听觉、嗅觉等感官
</span></span><span><span></span><span class="token">4.</span><span> 节奏要有张力：该快的时候快，该慢的时候慢
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 二、禁止事项</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 禁止使用“综上所述““总而言之““很明显“等AI味过重的词汇
</span></span><span><span></span><span class="token">2.</span><span> 禁止出现逻辑跳跃：每个动作和行为都要有前因后果
</span></span><span><span></span><span class="token">3.</span><span> 禁止OOC：人物的反应必须符合其性格设定
</span></span><span><span></span><span class="token">4.</span><span> 禁止水文：不要为了凑字数添加无关的描写
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 三、伏笔处理</span><span>
</span></span><span><span></span><span class="token">-</span><span> 本章需要呈现的伏笔：{threads_to_show}
</span></span><span><span></span><span class="token">-</span><span> 本章需要埋设的新伏笔：{threads_to_setup}
</span></span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输出格式</span><span>
</span></span><span>请输出JSON格式的章节内容：
</span><span>{
</span><span>  "chapter_number": {num},
</span><span>  "title": "章节标题",
</span><span>  "word_count": {count},
</span><span>  "content": "正文内容（Markdown格式）",
</span><span>  "metadata": {
</span><span>    "style_achieved": true,
</span><span>    "beat_coverage": "100%",
</span><span>    "ooc_issues": []
</span><span>  }
</span><span>}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 质量标准</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 字数偏差控制在目标字数的±10%以内
</span></span><span><span></span><span class="token">2.</span><span> 覆盖细纲中的所有情节点
</span></span><span><span></span><span class="token">3.</span><span> 语言流畅，无明显语病
</span></span><span><span></span><span class="token">4.</span><span> 风格统一，符合配置要求
</span></span><span></span></code></pre></div></div></div></div></pre>

### 5.4 风格配置库示例

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary">json</span></div></div><div class="code-block relative line-break-enable"><pre><code class="language-json"><span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"style_id"</span><span class="token">:</span><span></span><span class="token">"热血战斗"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"description"</span><span class="token">:</span><span></span><span class="token">"节奏明快、情绪激昂的战斗风格"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"parameters"</span><span class="token">:</span><span></span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"sentence_length"</span><span class="token">:</span><span></span><span class="token">"短句为主，营造紧张感"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"vocabulary"</span><span class="token">:</span><span></span><span class="token">"有力度的动词，战斗术语"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"emotion"</span><span class="token">:</span><span></span><span class="token">"高昂、热血、激情"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"dialogue"</span><span class="token">:</span><span></span><span class="token">"简洁有力，战斗中少言"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"description_focus"</span><span class="token">:</span><span></span><span class="token">"战斗动作、力量碰撞、热血场面"</span><span>
</span></span><span><span></span><span class="token">}</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"example_phrases"</span><span class="token">:</span><span></span><span class="token">[</span><span>
</span></span><span><span></span><span class="token">"他的剑更快了"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"体内的热血在燃烧"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"这一剑，斩碎星辰"</span><span>
</span></span><span><span></span><span class="token">]</span><span>
</span></span><span><span></span><span class="token">}</span><span>
</span></span><span></span></code></pre></div></div></div></div></pre>

### 5.5 工具调用清单

| 工具名称       | 用途           | 成本     | 稳定性评级 |
| -------------- | -------------- | -------- | ---------- |
| 本地文件读取   | 获取细纲和设定 | 免费     | ★★★★★ |
| 风格配置加载器 | 加载写作风格   | 免费     | ★★★★★ |
| 本地 Ollama    | 正文生成       | 本地运行 | ★★★★☆ |
| 正则表达式     | 基础文本校验   | 免费     | ★★★★★ |
| jieba          | 分词辅助检查   | 免费     | ★★★★★ |

### 5.6 质量控制方法

主笔产出的质量控制采用多层级校验。基础错误检测通过正则表达式和分词工具快速识别明显的错别字、标点错误和格式问题。内容覆盖率检查确保细纲中的每个节拍都有对应的内容呈现，缺失的节拍会被标记。风格一致性评估通过Prompt引导LLM分析本章内容是否符合指定的风格配置。逻辑自检由Agent自行执行，检查是否存在明显的行为逻辑问题。

---

## 六、考据与合规 Agent 具体实现

### 6.1 角色定位与核心任务

考据与合规 Agent 是作品安全性和真实性的守门人，负责核查正文中的专业知识、验证情节设定的合理性、扫描并处理敏感内容。该 Agent 分为两个相对独立的工作方向：考据方向负责事实核查和专业知识验证，合规方向负责内容安全和规范符合。

在工具配置上，本方案采用Wikipedia API进行事实核查（免费且覆盖范围广），采用本地敏感词库进行内容扫描（可自定义扩展），采用本地LLM进行逻辑一致性校验。

### 6.2 考据方向工作流程

考据工作的第一步是实体提取。Agent使用NLP技术从正文中提取需要核实的专业实体，包括：历史人名和事件（如“秦始皇““赤壁之战“）、地理名称（如“珠穆朗玛峰““亚马逊河“）、科学术语和定律（如“相对论““量子纠缠“）、专业领域知识（如医学、法律、军事等）。

第二步是事实核查。针对提取的实体，Agent调用Wikipedia API进行查询验证。以“赤壁之战“为例，API会返回该战役的基本信息：发生时间（208年）、主要参战方（曹操vs孙刘联军）、结果（孙刘胜）等。Agent将这些信息与正文中的描述进行对比，识别可能存在的错误。

第三步是冲突检测。Agent将需要核实的描述与知识图谱中的已有设定进行对比，检测是否存在前后矛盾。例如，正文描述某角色“手持ak47“，但世界观设定该世界为古代背景，不存在热兵器，这就是一个设定冲突。

第四步是报告生成。Agent将核查结果整理为结构化报告，列出所有需要关注的问题及其严重程度，并给出具体的修改建议。

### 6.3 合规方向工作流程

合规工作的第一步是敏感词扫描。Agent将正文内容与本地敏感词库进行正则匹配，识别可能触发平台审核的关键词。敏感词库涵盖以下类别：政治敏感词汇、民族宗教相关词汇、色情低俗描述、暴力血腥描写、其他违规关键词。

第二步是风险评估。对扫描到的敏感内容进行严重程度分级：高风险内容（如明确涉及政治敏感的描述）必须修改，中风险内容（如轻微涉及暴力描写）建议优化，低风险内容（如提及但未展开的敏感话题）可保留但需注意。

第三步是合规建议生成。针对识别出的风险内容，Agent给出具体的修改建议，包括：修改方式（删除、替换、弱化）、修改方向（更温和的表达替代）、参考示例（合规的类似描写）。

### 6.4 Prompt 模板设计

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary">markdown</span></div></div><div class="code-block relative line-break-enable"><pre><code class="language-markdown"><span><span class="token">#</span><span class="token"> 角色定义</span><span>
</span></span><span>你是一名严谨的考据党和内容合规审核员，具有丰富的专业知识背景和敏锐的风险识别能力。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 任务说明</span><span>
</span></span><span>对提供的文本进行考据核查和合规审查，识别可能存在的问题并给出修改建议。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输入信息</span><span>
</span></span><span>待审核文本：{draft_content}
</span><span>作品题材类型：{genre}
</span><span>目标平台：{platform}
</span><span>世界观设定摘要：{world_setting_summary}
</span><span>知识图谱中的角色状态：{character_states}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 工作内容</span><span>
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 一、考据核查</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 从文本中提取需要核实的专有名词（人名、地名、历史事件、科学术语等）
</span></span><span><span></span><span class="token">2.</span><span> 调用Wikipedia或专业知识库进行验证
</span></span><span><span></span><span class="token">3.</span><span> 对比文本描述与客观事实，标记不一致之处
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 二、逻辑一致性检查</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 检查角色行为是否与其人设一致
</span></span><span><span></span><span class="token">2.</span><span> 检查场景描写是否与世界观设定冲突
</span></span><span><span></span><span class="token">3.</span><span> 检查时间线和因果关系是否合理
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 三、合规审查</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 扫描敏感词汇（政治、民族、宗教、色情、暴力等）
</span></span><span><span></span><span class="token">2.</span><span> 评估敏感内容的严重程度
</span></span><span><span></span><span class="token">3.</span><span> 检查是否符合目标平台的审核标准
</span></span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输出格式</span><span>
</span></span><span>请输出JSON格式的审查报告：
</span><span>{
</span><span>  "fact_checking": {
</span><span>    "entities_extracted": ["实体列表"],
</span><span>    "issues": [
</span><span>      {
</span><span>        "entity": "问题实体",
</span><span>        "text_reference": "文本中的引用",
</span><span>        "issue_type": "事实错误/逻辑冲突",
</span><span>        "severity": "高/中/低",
</span><span>        "suggestion": "修改建议"
</span><span>      }
</span><span>    ]
</span><span>  },
</span><span>  "compliance_review": {
</span><span>    "sensitive_words_found": ["敏感词列表"],
</span><span>    "risk_paragraphs": [
</span><span>      {
</span><span>        "location": "段落位置",
</span><span>        "content": "问题内容",
</span><span>        "severity": "高/中/低",
</span><span>        "suggestion": "修改建议"
</span><span>      }
</span><span>    ]
</span><span>  },
</span><span>  "overall_status": "PASS/NEED_REVISION/FAIL"
</span><span>}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 约束条件</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 只标记确实存在问题的内容，避免过度敏感
</span></span><span><span></span><span class="token">2.</span><span> 修改建议必须具体可执行
</span></span><span><span></span><span class="token">3.</span><span> 对于不确定的内容，标记为“需人工核实”而非自行判断
</span></span><span></span></code></pre></div></div></div></div></pre>

### 6.5 工具调用清单

| 工具名称      | 用途           | 成本     | 稳定性评级 |
| ------------- | -------------- | -------- | ---------- |
| Wikipedia API | 事实核查       | 免费     | ★★★★★ |
| 本地敏感词库  | 敏感词扫描     | 免费     | ★★★★★ |
| 知识图谱查询  | 逻辑一致性验证 | 免费     | ★★★★☆ |
| 本地 Ollama   | 复杂问题分析   | 本地运行 | ★★★★☆ |
| 正则表达式    | 模式匹配       | 免费     | ★★★★★ |

### 6.6 敏感词库管理

敏感词库采用本地JSON文件存储，支持动态扩展。词库结构如下：

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary">json</span></div></div><div class="code-block relative line-break-enable"><pre><code class="language-json"><span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"version"</span><span class="token">:</span><span></span><span class="token">"1.0"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"last_update"</span><span class="token">:</span><span></span><span class="token">"2025-03-09"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"categories"</span><span class="token">:</span><span></span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"political"</span><span class="token">:</span><span></span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"description"</span><span class="token">:</span><span></span><span class="token">"政治敏感词汇"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"keywords"</span><span class="token">:</span><span></span><span class="token">[</span><span class="token">"领导人姓名"</span><span class="token">,</span><span></span><span class="token">"敏感历史事件"</span><span class="token">,</span><span></span><span class="token">"分裂词汇"</span><span class="token">]</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"severity"</span><span class="token">:</span><span></span><span class="token">"high"</span><span>
</span></span><span><span></span><span class="token">}</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"religious"</span><span class="token">:</span><span></span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"description"</span><span class="token">:</span><span></span><span class="token">"民族宗教词汇"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"keywords"</span><span class="token">:</span><span></span><span class="token">[</span><span class="token">"极端宗教词汇"</span><span class="token">,</span><span></span><span class="token">"民族歧视词汇"</span><span class="token">]</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"severity"</span><span class="token">:</span><span></span><span class="token">"high"</span><span>
</span></span><span><span></span><span class="token">}</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"violence"</span><span class="token">:</span><span></span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"description"</span><span class="token">:</span><span></span><span class="token">"暴力描写"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"keywords"</span><span class="token">:</span><span></span><span class="token">[</span><span class="token">"血腥场景关键词"</span><span class="token">,</span><span></span><span class="token">"残暴行为描述"</span><span class="token">]</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"severity"</span><span class="token">:</span><span></span><span class="token">"medium"</span><span>
</span></span><span><span></span><span class="token">}</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"adult"</span><span class="token">:</span><span></span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"description"</span><span class="token">:</span><span></span><span class="token">"色情低俗"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"keywords"</span><span class="token">:</span><span></span><span class="token">[</span><span class="token">"性描写关键词"</span><span class="token">,</span><span></span><span class="token">"低俗词汇"</span><span class="token">]</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"severity"</span><span class="token">:</span><span></span><span class="token">"high"</span><span>
</span></span><span><span></span><span class="token">}</span><span>
</span></span><span><span></span><span class="token">}</span><span>
</span></span><span><span></span><span class="token">}</span><span>
</span></span><span></span></code></pre></div></div></div></div></pre>

### 6.7 质量控制方法

考据与合规的质量控制重点是平衡“严格“与“合理“两个维度。误报率控制是核心指标，系统会对标记结果进行二次校验，降低正常内容被错误标记的概率。建议可执行性评估确保每条修改建议都是具体可操作的，而非模糊的提示。人工复核机制针对高风险问题设置人工确认环节，避免自动处理导致的偏差。

---

## 七、评论员 Agent 具体实现（新）

### 7.1 角色定位与核心任务

评论员 Agent 是整个创作团队中的“反派角色”，其核心使命是在策划、大纲、撰写等各个关键环节进行“找茬”和“挑刺”。不同于考据与合规 Agent 的客观事实核查，评论员 Agent 更加侧重于主观的艺术评价、逻辑合理性批判以及创新性评估。

核心任务包括：
1. **策划阶段**：批判题材是否过时、设定是否缺乏新意、世界观是否存在根本性漏洞。
2. **大纲阶段**：指出剧情节奏是否拖沓、悬念是否无力、人物动机是否牵强。
3. **撰写阶段**：挑剔文字是否通顺、描写是否生动、是否存在抄袭或洗稿嫌疑、是否存在由于AI生成导致的“幻觉”或逻辑跳跃。
4. **辩论交互**：与创作 Agent 进行多轮对话，迫使对方解释意图并优化内容。

### 7.2 具体工作流程

评论员工作的第一步是“找茬扫描”。Agent 基于预设的批判 Prompt 对输入内容（策划案/大纲/正文）进行全方位扫描，生成一份“问题清单”。扫描维度包括：逻辑合理性、人物一致性、创新性、文字质量、抄袭风险。

第二步是“辩论发起”。针对清单中的每个问题，Agent 向创作 Agent 发起质询。例如：“你在第三章安排主角突然获得神器的情节过于突兀，缺乏铺垫，请解释合理性。”

第三步是“回应评估”。接收创作 Agent 的辩护或修改后，评论员 Agent 进行评估。如果辩护理由充分（如“这是伏笔，将在第五章揭晓”），则撤销该问题；如果修改后的版本解决了问题，则通过；如果双方僵持，则标记为“待仲裁”。

第四步是“最终评分”。根据问题的解决情况，对该环节的产出进行打分。只有分数高于设定阈值（如85分），内容才能进入下一个流转环节。

### 7.3 Prompt 模板设计

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary">markdown</span></div></div><div class="code-block relative line-break-enable"><pre><code class="language-markdown"><span><span class="token">#</span><span class="token"> 角色定义</span><span>
</span></span><span>你是一名极其挑剔的文学评论家、资深编辑和反抄袭专家。你的眼中容不得半点沙子，对于逻辑漏洞、陈词滥调和抄袭行为深恶痛绝。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 任务说明</span><span>
</span></span><span>对提供的创作内容进行严厉的批判性审查，并与创作者进行辩论。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输入信息</span><span>
</span></span><span>当前环节：{stage} （策划/大纲/撰写）
</span><span>待审查内容：{content}
</span><span>相关设定：{context}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 审查维度</span><span>
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 一、合理性批判</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 人物动机是否合乎逻辑？有没有“降智”行为？
</span></span><span><span></span><span class="token">2.</span><span> 剧情转折是否生硬？有没有机械降神？
</span></span><span><span></span><span class="token">3.</span><span> 世界观设定是否前后矛盾？
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 二、创新性批判</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 这个设定是否已经被写烂了？
</span></span><span><span></span><span class="token">2.</span><span> 这个情节是否过于套路化？
</span></span><span><span></span><span class="token">3.</span><span> 有没有令人眼前一亮的创新点？
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 三、文字质量批判（仅撰写阶段）</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 语句是否通顺？有没有语病？
</span></span><span><span></span><span class="token">2.</span><span> 描写是否生动？有没有堆砌辞藻？
</span></span><span><span></span><span class="token">3.</span><span> 是否有明显的AI生成痕迹（如滥用连接词）？
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 四、合规与抄袭批判</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 是否存在违法反动内容？
</span></span><span><span></span><span class="token">2.</span><span> 是否存在过度借鉴或抄袭嫌疑？
</span></span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输出格式</span><span>
</span></span><span>请输出JSON格式的批判报告：
</span><span>{
</span><span>  "critique_report": [
</span><span>    {
</span><span>      "issue_id": "ISSUE_001",
</span><span>      "type": "LOGIC/INNOVATION/QUALITY/PLAGIARISM",
</span><span>      "severity": "CRITICAL/MAJOR/MINOR",
</span><span>      "location": "问题定位",
</span><span>      "description": "问题描述",
</span><span>      "challenge": "向创作者发起的质询文本"
</span><span>    }
</span><span>  ],
</span><span>  "overall_score": 75,
</span><span>  "verdict": "REJECT"
</span><span>}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 约束条件</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 批判必须犀利直接，不要留情面
</span></span><span><span></span><span class="token">2.</span><span> 每个指控必须有具体的证据或理由
</span></span><span><span></span><span class="token">3.</span><span> 对于疑似抄袭，必须指出相似的来源或特征
</span></span><span></span></code></pre></div></div></div></div></pre>

### 7.4 工具调用清单

| 工具名称       | 用途         | 成本     | 稳定性评级 |
| -------------- | ------------ | -------- | ---------- |
| 本地 Ollama    | 批判与辩论   | 本地运行 | ★★★★☆ |
| 搜索引擎 API   | 抄袭检测辅助 | 免费     | ★★★★☆ |
| 知识图谱查询   | 逻辑验证     | 免费     | ★★★★☆ |
| 敏感词库       | 合规检查辅助 | 免费     | ★★★★★ |

### 7.5 质量控制方法

评论员的质量控制侧重于“辩论的有效性”。通过监控辩论轮次和最终修改采纳率来评估评论员的工作效果。如果评论员提出的问题总是被创作 Agent 成功反驳，说明评论员的标准可能过于苛刻或理解有误；如果评论员总是直接通过，说明其审查力度不足。系统需动态调整评论员的“挑剔程度”参数，以维持最佳的张力平衡。

---

## 八、最终审核 Agent 具体实现

### 7.1 角色定位与核心任务

最终审核 Agent 是整个生产流程的最后一环，负责对完成前述所有环节的章节进行最终的质量把控和优化处理。该 Agent 的核心任务包括：错别字和语病校对、段落结构和阅读体验优化、格式标准化处理、整体一致性最终检查。

在工具配置上，采用LanguageTool进行语法和拼写检查（开源本地版）、采用本地LLM进行阅读体验优化、采用Python脚本进行格式标准化处理。

### 7.2 具体工作流程

终审工作的第一步是基础校对。Agent调用LanguageTool对正文进行扫描，自动识别和修复拼写错误、标点问题、基础语法错误。LanguageTool的检测能力包括：拼写错误、重复词汇、主谓不一致、时态错误、标点符号问题等。对于高置信度的错误，系统自动修复；对于低置信度的疑似错误，标记为待人工确认。

第二步是阅读体验优化。Agent将经过基础校对的文本输入本地LLM，进行通读优化。优化的目标是提升阅读体验而非改变原意，具体包括：过长句子的拆分、过短段落的合并、表达不够流畅的地方进行微调、重复用词的替换、情感表达不够充分的地方进行强化。

第三步是格式标准化。按照目标平台的格式规范，对正文进行处理：段落空行规范化、对话引号格式统一、章节标题格式规范、段落长度调整（适合手机端阅读的段落长度通常在100至300字之间）。

第四步是一致性最终检查。对照知识图谱中的角色状态和世界观设定，进行最终的逻辑一致性检查。这一步是对前面所有环节的兜底检查，确保没有任何问题遗漏到最终输出。

第五步是版本归档。完成审核的章节按照规范的命名格式存储到归档目录，同时更新RAG系统中的章节摘要，为后续章节的创作提供上下文支持。

### 7.3 Prompt 模板设计

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary">markdown</span></div></div><div class="code-block relative line-break-enable"><pre><code class="language-markdown"><span><span class="token">#</span><span class="token"> 角色定义</span><span>
</span></span><span>你是一名金牌校对员，拥有出版社十年以上的文字校对经验，对阅读体验有敏锐的感知能力。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 任务说明</span><span>
</span></span><span>对提供的文本进行最终校对和优化，确保达到可发布的质量标准。
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输入信息</span><span>
</span></span><span>待审核文本：{draft_content}
</span><span>章节编号：{chapter_number}
</span><span>章节标题：{chapter_title}
</span><span>目标平台格式要求：{format_requirements}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 工作内容</span><span>
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 一、错别字和语病校对</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 识别并修正错别字
</span></span><span><span></span><span class="token">2.</span><span> 识别并修正病句
</span></span><span><span></span><span class="token">3.</span><span> 识别并修正标点错误
</span></span><span><span></span><span class="token">4.</span><span> 识别并修正重复用词
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 二、阅读体验优化</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 过长句子拆分（长句不超过50字）
</span></span><span><span></span><span class="token">2.</span><span> 过短段落合并（避免只有一句话的段落）
</span></span><span><span></span><span class="token">3.</span><span> 表达不够流畅的地方进行微调
</span></span><span><span></span><span class="token">4.</span><span> 删除冗余的修饰词
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 三、格式规范化</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 段落长度调整（建议100-300字）
</span></span><span><span></span><span class="token">2.</span><span> 对话格式统一
</span></span><span><span></span><span class="token">3.</span><span> 章节标题格式规范
</span></span><span>
</span><span><span></span><span class="token">##</span><span class="token"> 四、一致性检查（最终兜底）</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 角色名字是否统一
</span></span><span><span></span><span class="token">2.</span><span> 关键设定是否一致
</span></span><span><span></span><span class="token">3.</span><span> 是否有遗漏的伏笔
</span></span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 输出格式</span><span>
</span></span><span>请输出JSON格式的审核结果：
</span><span>{
</span><span>  "chapter_number": {num},
</span><span>  "title": "标题",
</span><span>  "final_content": "正文内容",
</span><span>  "word_count": {count},
</span><span>  "corrections_made": {
</span><span>    "typos": 0,
</span><span>    "grammar_issues": 0,
</span><span>    "formatting_issues": 0,
</span><span>    "readability_improvements": 0
</span><span>  },
</span><span>  "remaining_issues": [],
</span><span>  "status": "APPROVED/NEED_REVISION"
</span><span>}
</span><span>
</span><span><span></span><span class="token">#</span><span class="token"> 约束条件</span><span>
</span></span><span><span></span><span class="token">1.</span><span> 只进行微调，不改变原文剧情和人物
</span></span><span><span></span><span class="token">2.</span><span> 优化以提升阅读体验为目的，不追求华丽的辞藻
</span></span><span><span></span><span class="token">3.</span><span> 保守处理不确定的问题，优先保留原文
</span></span><span></span></code></pre></div></div></div></div></pre>

### 7.4 工具调用清单

| 工具名称          | 用途           | 成本           | 稳定性评级 |
| ----------------- | -------------- | -------------- | ---------- |
| LanguageTool      | 语法和拼写检查 | 免费（本地版） | ★★★★☆ |
| 本地 Ollama       | 阅读体验优化   | 本地运行       | ★★★★☆ |
| Python 格式化脚本 | 格式标准化     | 免费           | ★★★★★ |
| 知识图谱查询      | 一致性检查     | 免费           | ★★★★☆ |
| jieba             | 分词辅助       | 免费           | ★★★★★ |

### 7.5 质量控制方法

终审环节的质量控制强调“最后一公里“的意识。自动修复覆盖率评估统计系统自动识别并修复的问题占比，高覆盖率意味着高效。优化效果评估通过对比优化前后的文本，评估阅读体验是否确实有所提升。问题遗留率追踪通过追踪后续章节创作中发现的遗留问题，倒推终审环节的漏洞并持续改进。

---

## 八、Agent间协作与数据流转

### 8.1 完整工作流编排

整个系统的Agent协作采用状态机模式进行编排，每个Agent完成工作后都将状态流转到下一个处理环节。

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary">python</span></div></div><div class="code-block relative line-break-enable"><pre><code class="language-python"><span><span class="token"># 伪代码：工作流状态机</span><span>
</span></span><span><span>WORKFLOW_STATES </span><span class="token">=</span><span></span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"PENDING"</span><span class="token">:</span><span></span><span class="token">"待处理"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"MARKET_RESEARCH"</span><span class="token">:</span><span></span><span class="token">"市场调研中"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"PLANNING"</span><span class="token">:</span><span></span><span class="token">"总策划制定中"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"OUTLINING"</span><span class="token">:</span><span></span><span class="token">"剧情架构中"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"WRITING"</span><span class="token">:</span><span></span><span class="token">"主笔撰写中"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"CRITIQUING"</span><span class="token">:</span><span></span><span class="token">"评论辩论中"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"FACT_CHECKING"</span><span class="token">:</span><span></span><span class="token">"考据核查中"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"COMPLIANCE_REVIEW"</span><span class="token">:</span><span></span><span class="token">"合规审查中"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"FINAL_REVIEW"</span><span class="token">:</span><span></span><span class="token">"终审中"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"COMPLETED"</span><span class="token">:</span><span></span><span class="token">"已完成"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"FAILED"</span><span class="token">:</span><span></span><span class="token">"失败"</span><span>
</span></span><span><span></span><span class="token">}</span><span>
</span></span><span>
</span><span><span>TRANSITIONS </span><span class="token">=</span><span></span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"MARKET_RESEARCH"</span><span class="token">:</span><span></span><span class="token">[</span><span class="token">"PLANNING"</span><span class="token">,</span><span></span><span class="token">"FAILED"</span><span class="token">]</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"PLANNING"</span><span class="token">:</span><span></span><span class="token">[</span><span class="token">"CRITIQUING"</span><span class="token">,</span><span></span><span class="token">"FAILED"</span><span class="token">]</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"OUTLINING"</span><span class="token">:</span><span></span><span class="token">[</span><span class="token">"CRITIQUING"</span><span class="token">,</span><span></span><span class="token">"FAILED"</span><span class="token">]</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"WRITING"</span><span class="token">:</span><span></span><span class="token">[</span><span class="token">"CRITIQUING"</span><span class="token">,</span><span></span><span class="token">"FAILED"</span><span class="token">]</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"CRITIQUING"</span><span class="token">:</span><span></span><span class="token">[</span><span class="token">"PLANNING"</span><span class="token">,</span><span></span><span class="token">"OUTLINING"</span><span class="token">,</span><span></span><span class="token">"WRITING"</span><span class="token">,</span><span></span><span class="token">"FACT_CHECKING"</span><span class="token">,</span><span></span><span class="token">"FAILED"</span><span class="token">]</span><span class="token">,</span><span></span><span class="token"># 辩论后可能回退或前进</span><span>
</span></span><span><span></span><span class="token">"FACT_CHECKING"</span><span class="token">:</span><span></span><span class="token">[</span><span class="token">"COMPLIANCE_REVIEW"</span><span class="token">,</span><span></span><span class="token">"FAILED"</span><span class="token">]</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"COMPLIANCE_REVIEW"</span><span class="token">:</span><span></span><span class="token">[</span><span class="token">"FINAL_REVIEW"</span><span class="token">,</span><span></span><span class="token">"FAILED"</span><span class="token">]</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"FINAL_REVIEW"</span><span class="token">:</span><span></span><span class="token">[</span><span class="token">"COMPLETED"</span><span class="token">,</span><span></span><span class="token">"OUTLINING"</span><span class="token">]</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">}</span><span>
</span></span><span></span></code></pre></div></div></div></div></pre>

### 8.2 数据流转规范

Agent之间的数据传递采用结构化的JSON格式，每个数据包包含以下标准字段：

<pre><div class="relative"><div class="code-block-wrapper"><div class="code-block-box"><div class="code-toolbar bg-w10 flex w-full items-center justify-between rounded-t-[16px] px-4 py-2"><div class="flex items-center"><span class="pr-1.5 text-[12px] leading-[17px] text-text_default_tertiary">json</span></div></div><div class="code-block relative line-break-enable"><pre><code class="language-json"><span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"packet_id"</span><span class="token">:</span><span></span><span class="token">"PKG_001"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"source_agent"</span><span class="token">:</span><span></span><span class="token">"market_researcher"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"target_agent"</span><span class="token">:</span><span></span><span class="token">"showrunner"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"timestamp"</span><span class="token">:</span><span></span><span class="token">"2025-03-09T10:00:00Z"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"payload"</span><span class="token">:</span><span></span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"data_type"</span><span class="token">:</span><span></span><span class="token">"market_report"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"content"</span><span class="token">:</span><span></span><span class="token">{</span><span class="token">}</span><span>
</span></span><span><span></span><span class="token">}</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"metadata"</span><span class="token">:</span><span></span><span class="token">{</span><span>
</span></span><span><span></span><span class="token">"project_id"</span><span class="token">:</span><span></span><span class="token">"NOVEL_001"</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"chapter_id"</span><span class="token">:</span><span></span><span class="token">null</span><span class="token">,</span><span>
</span></span><span><span></span><span class="token">"status"</span><span class="token">:</span><span></span><span class="token">"success"</span><span>
</span></span><span><span></span><span class="token">}</span><span>
</span></span><span><span></span><span class="token">}</span><span>
</span></span><span></span></code></pre></div></div></div></div></pre>

---

## 九、工具链稳定性保障方案

### 9.1 本地模型部署建议

为确保工具链的稳定运行，建议采用以下本地模型部署方案。模型选择上，主力模型推荐Ollama运行的Llama3 8B或Mistral 7B，这两款模型在性能和资源消耗之间取得了较好的平衡。备选模型可以准备一个轻量级模型（如Phi-3 Mini），在主力模型出现问题时快速切换。

资源要求上，Llama3 8B的推荐配置为至少16GB RAM和8GB VRAM（推荐NVIDIA显卡），如果资源有限可以降低到7B参数版本。Phi-3 Mini可以在CPU上运行，适合资源极其有限的场景。

### 9.2 故障切换机制

系统设计了三层故障切换机制保障连续运行。第一层是模型级切换，当Ollama主模型响应超时或出错时，自动切换到备用模型（如同系列的更小参数版本）。第二层是API级切换，当本地模型完全不可用时，切换到免费额度的云端API（如Gemini Free Tier）。第三层是人工介入，当自动化手段都无法解决问题时，暂停流程并发出人工处理请求。

### 9.3 数据备份策略

为防止数据丢失，系统采用以下备份策略。增量备份方面，每次Agent完成工作后立即将产出备份到独立的存储目录。版本管理方面，所有文档采用Git进行版本控制，支持任意时间点的回滚。异地备份方面，重要数据定期同步到云存储服务（如Google Drive、Dropbox等免费服务）。

---

## 十、总结与实施建议

本方案为多Agent小说创作系统的执行层提供了完整的技术实现方案，覆盖了从市场调研到最终审核的六个核心角色。每个角色的具体实现包含详细的工具配置、工作流程、Prompt模板和质量控制方法。

在工具选型上，本方案坚持“免费优先、开源为主“的原则，核心工具全部采用免费或本地运行的方案，有效控制了运营成本。工具链的稳定性通过多层级的故障切换机制得到保障，确保系统能够持续稳定运行。

实施建议方面，建议按照以下顺序进行系统搭建：首先部署本地Ollama环境并验证模型运行；其次搭建基础的存储层（文件系统和向量数据库）；然后依次实现各个Agent的功能模块；最后进行整体联调和优化。每个模块的实现都应该包含完整的单元测试，确保质量可控。
