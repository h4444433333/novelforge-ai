# Tasks

- [x] Task 1: 补齐连续性校验能力并结构化输出
  - [x] SubTask 1.1: 在 `logic_guard.py` 实现地点连续性与物品持有校验，移除占位返回。
  - [x] SubTask 1.2: 扩展问题输出字段，包含 `evidence_span`、`rewrite_hint`、`signature`。
  - [x] SubTask 1.3: 为校验器新增单元测试，覆盖设定冲突与承接断裂样例。

- [x] Task 2: 改造连续性扫描异常处理与严重度分类
  - [x] SubTask 2.1: 在 `scheduler.py` 的故事质量扫描中返回显式错误状态与错误码。
  - [x] SubTask 2.2: 将 `major` 细分为 `blocking_major` 与 `non_blocking_major`。
  - [x] SubTask 2.3: 调整逻辑放行条件，要求 `critical==0 && blocking_major==0 && scan_error==false`。

- [x] Task 3: 引入自动收敛修复控制器
  - [x] SubTask 3.1: 增加问题签名跟踪、停滞轮次统计、总轮次预算配置。
  - [x] SubTask 3.2: 实现策略升级链路（最小补丁→桥接补丁→局部重写→受限重写）。
  - [x] SubTask 3.3: 在不收敛时选择最佳候选并终止自动流程，避免无限循环。

- [x] Task 4: 增加“定点修复后全章复核”并优化状态流转
  - [x] SubTask 4.1: 在定点修复后新增全章通顺与一致性复核步骤。
  - [x] SubTask 4.2: 实现新增问题阈值校验与候选回滚机制。
  - [x] SubTask 4.3: 将修复后流转优先调整为快速逻辑复检，再进入全量评审。

- [x] Task 5: 端到端验证与观测增强
  - [x] SubTask 5.1: 构造“都市设定+马车冲突”“王叔承接断裂”回归样例。
  - [x] SubTask 5.2: 验证问题数量收敛曲线与最终自动产出路径。
  - [x] SubTask 5.3: 更新日志字段，确保可追踪扫描错误、策略升级与终止原因。

# Task Dependencies
- Task 2 depends on Task 1
- Task 3 depends on Task 2
- Task 4 depends on Task 3
- Task 5 depends on Task 1, Task 2, Task 3, Task 4
