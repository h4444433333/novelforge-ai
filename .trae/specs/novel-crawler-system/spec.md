# Novel Crawler System Spec

## Why
当前系统缺乏真实的、不同风格的小说语料作为风格借鉴和防抄袭比对的基准。我们需要一个自动化的数据爬取系统，能够定期下载、分类保存多种风格的网络小说，以构建本地的小说知识库。

## What Changes
- 在 `src/crawl` 目录下新增小说数据爬取模块。
- 实现基于防爬穿透（如 `cloudscraper` 或类似技术）的爬虫引擎。
- 实现语料分类保存机制，按照风格标签（如：狗血、悬疑、古风等）和作者信息组织目录结构。
- 提供简单的命令行入口或定时任务调度接口，以便定期更新小说库。
- 将抓取的数据统一存储到 `data/reference_novels/` 目录下。

## Impact
- Affected specs: 风格 RAG 检索、防抄袭系统（后续依赖此数据）。
- Affected code: 新增 `src/crawl/*` 目录及相关脚本，不影响现有核心生成逻辑。

## ADDED Requirements
### Requirement: 基础爬虫引擎
系统 SHALL 提供一个能够绕过基础防爬机制的网页抓取工具。

#### Scenario: 抓取受保护的页面
- **WHEN** 爬虫请求目标小说网站页面
- **THEN** 引擎能成功返回 HTML 内容，而不会被 403 拦截

### Requirement: 小说元数据与正文解析
系统 SHALL 能够从目标页面中解析出小说的书名、作者、简介、标签和正文内容。

#### Scenario: 解析小说详情页
- **WHEN** 提供一个小说目录页或详情页 URL
- **THEN** 系统提取出该小说的元数据（风格标签等）和所有章节的链接列表

### Requirement: 分类存储与落盘
系统 SHALL 按照风格标签将下载的小说正文存储为纯文本文件。

#### Scenario: 保存小说正文
- **WHEN** 一本小说的章节抓取完成
- **THEN** 将其保存到 `data/reference_novels/{style_tag}/{novel_name}_{author}.txt`
- **AND** 文本内容经过基础清洗（去除广告、乱码等无意义字符）

### Requirement: 批量与定期更新接口
系统 SHALL 提供批量抓取配置和触发接口。

#### Scenario: 执行批量抓取任务
- **WHEN** 运维人员运行爬虫启动脚本
- **THEN** 系统读取配置列表（包含多个目标小说的 URL 或搜索关键词），按顺序执行抓取并分类保存

## MODIFIED Requirements
### Requirement: 无
无修改现有需求。

## REMOVED Requirements
### Requirement: 无
无移除现有需求。