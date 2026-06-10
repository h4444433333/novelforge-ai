# 最小可运行调度器状态机实现草图（含断点恢复）

## 1. 目标与范围

本草图面向“可尽快跑起来”的实现，不追求一次性全功能，而是优先保证：

1. 长流程可持续推进（按章节）
2. 任意阶段异常可恢复
3. 状态可观测、可回退、可重试

MVP 范围只覆盖单项目调度（单小说），并串联以下阶段：

- OUTLINING（大纲）
- CRITIQUING（评论门禁）
- DRAFTING（撰写）
- CRITIQUING（评论门禁）
- LOGIC_VERIFYING（逻辑校验）
- COMPLIANCE_REVIEWING（合规）
- REVIEWING（终审）
- COMPLETED（完成）

不在本版范围：

- 多项目并行抢占调度
- 分布式队列
- 自动负载均衡
- 复杂权限系统

---

## 2. 总体架构

最小实现采用“单进程 Worker + 文件状态存储”：

```text
Scheduler API (触发/恢复/暂停)
        │
        ▼
State Machine Engine  ────► Task Executor(Agent适配层)
        │                          │
        │                          ├── outlineAgent
        │                          ├── criticAgent
        │                          ├── writerAgent
        │                          ├── logicGuard
        │                          ├── complianceAgent
        │                          └── finalReviewAgent
        ▼
StateStore(JSON) + CheckpointStore(JSON) + EventLog(JSONL)
```

推荐目录（MVP）：

```text
runtime/
  scheduler_state.json          # 全局运行态
  chapters/
    ch001.task.json             # 章节任务状态
    ch002.task.json
  checkpoints/
    ch001.outlining.ckpt.json   # 阶段检查点
    ch001.drafting.ckpt.json
  events/
    scheduler.events.jsonl      # 事件流
  locks/
    scheduler.lock              # 单实例锁
```

---

## 3. 状态机定义

### 3.1 章节状态枚举

```text
PENDING
OUTLINING
CRITIQUING_PLAN
DRAFTING
CRITIQUING_DRAFT
LOGIC_VERIFYING
COMPLIANCE_REVIEWING
REVIEWING
COMPLETED
FAILED
PAUSED
```

说明：为了避免一个 `CRITIQUING` 混淆上下文，MVP 中拆成 `CRITIQUING_PLAN` 与 `CRITIQUING_DRAFT`。

### 3.2 合法迁移

```text
PENDING -> OUTLINING
OUTLINING -> CRITIQUING_PLAN | FAILED
CRITIQUING_PLAN -> OUTLINING | DRAFTING | FAILED
DRAFTING -> CRITIQUING_DRAFT | FAILED
CRITIQUING_DRAFT -> DRAFTING | LOGIC_VERIFYING | FAILED
LOGIC_VERIFYING -> DRAFTING | COMPLIANCE_REVIEWING | FAILED
COMPLIANCE_REVIEWING -> DRAFTING | REVIEWING | FAILED
REVIEWING -> COMPLETED | DRAFTING | FAILED
FAILED -> 上一可恢复状态 | PAUSED
PAUSED -> 恢复前状态
```

### 3.3 迁移规则

- 任何迁移必须写事件日志后再落状态
- 每次进入新状态前先写检查点
- 只允许按迁移表跳转，非法跳转直接拒绝
- 同一章节同一状态执行必须幂等

---

## 4. 运行主循环（不是 for，而是事件驱动 while）

```python
def scheduler_loop():
    acquire_lock("runtime/locks/scheduler.lock")
    state = load_scheduler_state()

    while state.running:
        task = pick_next_chapter_task(state)
        if not task:
            sleep(1000)
            continue

        try:
            ensure_checkpoint(task)
            result = execute_state(task)   # 调对应 Agent
            next_state = reduce_transition(task.state, result)
            persist_transition(task, next_state, result)

        except RecoverableError as e:
            record_event("STATE_RETRY", task, error=e)
            retry_or_backoff(task)

        except FatalError as e:
            record_event("STATE_FAILED", task, error=e)
            move_to_failed(task, error=e)

        heartbeat(state)
```

`execute_state(task)` 最小分发：

- `OUTLINING` -> `outlineAgent.generate()`
- `CRITIQUING_PLAN` -> `criticAgent.review_plan()`
- `DRAFTING` -> `writerAgent.draft()`
- `CRITIQUING_DRAFT` -> `criticAgent.review_draft()`
- `LOGIC_VERIFYING` -> `logicGuard.verify()`
- `COMPLIANCE_REVIEWING` -> `complianceAgent.scan()`
- `REVIEWING` -> `finalReviewAgent.polish()`

---

## 4.1 章节大小策略（动态，不固定死）

不建议一开始把每章字数固定成同一个值。MVP 推荐“宽范围约束 + 剧情优先落点”。

### 策略核心

- 每章使用较宽区间，而不是固定值：例如 `1500-3500`。
- 每章附带剧情权重：`LOW / MEDIUM / HIGH / CLIMAX`。
- 根据权重映射目标字数：
  - `LOW`：0.8x 基准字数
  - `MEDIUM`：1.0x 基准字数
  - `HIGH`：1.2x 基准字数
  - `CLIMAX`：1.4x 基准字数
- 调度器在章节进入 `DRAFTING` 前动态写入 `targetWordCount` 和 `allowedRange`，但只做“建议”，不做硬性拦截。

### 故事优先规则（不强行纠偏）

- 字数策略只作为“导航线”，不作为“闸门”。
- 章节是否继续扩写或收束，优先由剧情完整性决定。
- 若章节已达到剧情闭环，即使低于目标点也允许通过。
- 若章节尚未完成关键冲突，即使超过目标点也允许继续写作。
- 仅在极端超长时给出提醒（例如超出区间上限 40%），由作者或评论员决定是否拆章。

### 最小实现字段

在 `ch001.task.json` 增加：

```json
{
  "sizePolicy": {
    "baseWords": 2200,
    "weight": "HIGH",
    "targetWordCount": 2640,
    "allowedRange": [1800, 3600],
    "policyMode": "soft"
  }
}
```

### 为什么这样更稳

- 跟剧情走：高潮章自然更长，过渡章自然更短。
- 尊重创作：不因机械纠偏打断叙事节奏。
- 好实现：只是在 `DRAFTING` 前多一步“建议字数计算”，不破坏主状态机。

---

## 5. 断点恢复机制（核心）

### 5.1 检查点内容

每次阶段执行前后都写入 checkpoint：

```json
{
  "chapterId": "ch001",
  "state": "DRAFTING",
  "attempt": 2,
  "inputRef": "runtime/chapters/ch001.task.json",
  "outputRef": "runtime/work/ch001.draft.v2.md",
  "startedAt": "2026-03-09T10:00:00Z",
  "updatedAt": "2026-03-09T10:12:00Z",
  "agentTraceId": "trace_xxx",
  "resumeToken": "writer:cursor:1280"
}
```

### 5.2 恢复流程

进程重启后执行：

1. 读取 `scheduler_state.json`
2. 扫描所有 `chapters/*.task.json`
3. 找出 `IN_PROGRESS` 或 `FAILED(可恢复)` 任务
4. 加载最近 checkpoint
5. 根据 `resumeToken` 继续，若不支持续写则从该状态重跑

### 5.3 恢复优先级

- 优先恢复“已写入输出但未提交迁移”的任务
- 其次恢复“执行中断未产出输出”的任务
- 最后处理长期 `FAILED` 任务

---

## 6. 异常分类与处理策略

### 6.1 可恢复异常（Recoverable）

- API 超时
- 网络抖动
- 限流
- 临时文件写入失败

处理：指数退避重试（例如 1s/2s/4s/8s，上限 5 次）。

### 6.2 需回退异常（Business Failed）

- 评论员拒绝（分数未达标）
- 逻辑守卫失败（严重冲突）
- 合规审查失败

处理：按状态机回退：

- `CRITIQUING_PLAN` 失败 -> 回 `OUTLINING`
- `CRITIQUING_DRAFT` 失败 -> 回 `DRAFTING`
- `LOGIC_VERIFYING` 失败 -> 回 `DRAFTING`
- `COMPLIANCE_REVIEWING` 失败 -> 回 `DRAFTING`

### 6.3 致命异常（Fatal）

- 状态文件损坏
- 非法状态迁移
- 核心依赖不可用且超过重试阈值

处理：章节置 `FAILED`，调度器继续处理其他章节，并发出告警。

---

## 7. 幂等与一致性设计

### 7.1 幂等键

每次执行使用：`chapterId + state + attempt` 作为幂等键。

若检测到相同幂等键已成功提交，则直接跳过，避免重复生成。

### 7.2 两阶段提交（简化版）

1. 先写 `event: STATE_EXECUTED`
2. 再写 `chapter.task.state = NEXT_STATE`
3. 最后写 `event: STATE_COMMITTED`

恢复时若看到 EXECUTED 但无 COMMITTED，则进行补提交或回滚。

---

## 8. 最小数据结构

### 8.1 章节任务（ch001.task.json）

```json
{
  "chapterId": "ch001",
  "title": "第一章",
  "state": "OUTLINING",
  "prevState": "PENDING",
  "attempt": 0,
  "maxAttempts": 5,
  "priority": "HIGH",
  "updatedAt": "2026-03-09T10:00:00Z",
  "lastError": null,
  "artifacts": {
    "outline": null,
    "draft": null,
    "review": null
  }
}
```

### 8.2 调度器全局状态（scheduler_state.json）

```json
{
  "running": true,
  "version": "mvp-0.1",
  "lastHeartbeat": "2026-03-09T10:00:00Z",
  "activeChapterId": "ch001",
  "queue": ["ch001", "ch002", "ch003"]
}
```

### 8.3 事件日志（scheduler.events.jsonl）

```json
{"ts":"2026-03-09T10:00:01Z","type":"STATE_ENTER","chapterId":"ch001","state":"OUTLINING"}
{"ts":"2026-03-09T10:01:32Z","type":"STATE_EXECUTED","chapterId":"ch001","state":"OUTLINING"}
{"ts":"2026-03-09T10:01:33Z","type":"STATE_COMMITTED","chapterId":"ch001","from":"OUTLINING","to":"CRITIQUING_PLAN"}
```

---

## 9. 最小 API 草图

- `POST /scheduler/start`：启动调度器
- `POST /scheduler/pause`：暂停
- `POST /scheduler/resume`：恢复
- `POST /scheduler/recover`：执行恢复扫描
- `POST /chapters/{id}/retry`：重试失败章节
- `POST /chapters/{id}/rollback?state=DRAFTING`：人工回滚
- `GET /scheduler/state`：查看全局状态
- `GET /chapters/{id}`：查看章节状态与错误

---

## 10. 与现有文档对齐点

- 与 `design.md` 对齐：章节阶段推进 + 评论员门禁 + 回退重写。
- 与 `project_structure.md` 对齐：运行时状态目录、checkpoint、backup/snapshot。
- 与 `ui.md` 对齐：进度中心可视化字段（状态、风险、重试/回退操作）。

---

## 11. MVP 实施步骤（建议一周版）

### Day 1-2

- 建立目录与 JSON 数据结构
- 实现状态迁移校验器
- 实现事件日志写入

### Day 3-4

- 实现调度主循环与 Agent 分发器
- 接入 OUTLINING / DRAFTING / CRITIQUING_DRAFT 三个最关键阶段

### Day 5

- 实现 checkpoint 与进程重启恢复
- 实现 retry/backoff

### Day 6

- 接入 LOGIC_VERIFYING / COMPLIANCE_REVIEWING / REVIEWING
- 实现 FAILED -> rollback/retry 工具接口

### Day 7

- 压测 100 章任务流转
- 验证中断恢复（kill 进程、重启后继续）
- 输出验收报告

---

## 12. 验收用例（必须通过）

1. **正常流转**：章节可从 PENDING 到 COMPLETED。
2. **评论拒绝回退**：`CRITIQUING_DRAFT` 拒绝后回 `DRAFTING`。
3. **逻辑失败回退**：`LOGIC_VERIFYING` 失败后回 `DRAFTING`。
4. **进程中断恢复**：执行中 kill 进程，重启后从最近 checkpoint 继续。
5. **幂等防重**：同一状态重复触发不会产生重复产出。
6. **日志可追溯**：任意章节可还原完整状态迁移路径。

---

## 13. 后续增强方向（MVP 之后）

- 从文件存储升级到 SQLite/PostgreSQL 状态存储
- 引入消息队列（如 Redis Stream）支持并发 worker
- 增加优先级抢占与 SLA 调度
- 增加可视化运维面板（队列长度、失败率、恢复耗时）
