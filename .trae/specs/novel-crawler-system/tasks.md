# Tasks
- [x] Task 1: 搭建爬虫基础框架
  - [x] SubTask 1.1: 创建 `src/crawl` 目录及基础项目结构（如 `engine.py`, `parser.py`, `config.py`）。
  - [x] SubTask 1.2: 引入 `cloudscraper` 和 `BeautifulSoup4` 作为基础抓取与解析依赖，并更新 `requirements.txt`。

- [x] Task 2: 实现小说信息解析器
  - [x] SubTask 2.1: 实现目录页解析（提取书名、作者、风格标签、章节列表）。
  - [x] SubTask 2.2: 实现正文页解析（提取纯文本，进行基础清洗去重/去广告）。
  - [x] SubTask 2.3: 针对至少一个防爬较弱的测试站点（或提供通用提取规则）完成解析器适配。

- [x] Task 3: 实现存储与分类模块
  - [x] SubTask 3.1: 编写数据落盘逻辑，按 `data/reference_novels/{style_tag}/{title}_{author}.txt` 的结构保存文件。
  - [x] SubTask 3.2: 支持追加写入模式（定期更新时只下载新章节）。

- [x] Task 4: 提供调度入口与配置
  - [x] SubTask 4.1: 创建 `scripts/run_crawler.py` 作为命令行入口。
  - [x] SubTask 4.2: 提供一个示例配置文件（如 JSON 或 YAML），列出待抓取的小说清单及其目标风格标签。

# Task Dependencies
- Task 2 depends on Task 1
- Task 3 depends on Task 2
- Task 4 depends on Task 3