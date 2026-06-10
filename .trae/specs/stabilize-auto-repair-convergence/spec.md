# 自动收敛修复流程 Spec

## Why
当前章节生产在“连续性检测偏弱 + 扫描异常静默 + 仅拦截 critical + 多层重试叠加”下，容易陷入反复评审回路，导致问题已识别但无法稳定收敛到可发布正文。需要将流程从“反复校验”升级为“问题驱动自动修复并收敛”。

## What Changes
- 增强逻辑校验器，补齐占位规则并输出结构化问题（含证据片段与修复提示）。
- 取消连续性扫描异常静默，统一输出可观测错误状态与错误码。
- 引入 `blocking_major` 严重度，和 `critical` 一并作为阻断条件。
- 新增自动修复收敛控制：问题签名跟踪、停滞检测、策略升级、自动终止与保底产出。
- 新增“定点修复后全章通顺复核”阶段，保证局部修复不破坏全文流畅性与逻辑一致性。
- 调整状态流转，减少修复后直接回到全量评审导致的振荡。

## Impact
- Affected specs: 章节生成流程、逻辑校验能力、自动修复策略、质量验收策略
- Affected code: `src/core/logic_guard.py`, `src/scheduler.py`, `src/agents/critic.py`, `logs/scheduler.events.jsonl`（观测）

## ADDED Requirements
### Requirement: 结构化连续性校验
系统 SHALL 对章节执行结构化连续性校验，输出可机器消费的问题对象，而非仅文本提示。

#### Scenario: 校验输出结构化问题
- **WHEN** 系统在逻辑校验阶段扫描章节内容
- **THEN** 输出问题列表，至少包含 `rule`, `severity`, `description`, `evidence_span`, `rewrite_hint`, `signature`

### Requirement: 扫描失败可观测
系统 SHALL 在连续性扫描失败时返回错误状态，不得以空问题列表静默降级。

#### Scenario: 扫描异常
- **WHEN** 模型响应无法解析或校验扫描抛出异常
- **THEN** 结果包含 `scan_error=true` 与 `error_code`
- **AND** 流程不判定为“无问题通过”

### Requirement: 自动收敛修复控制器
系统 SHALL 追踪问题收敛性，并在不收敛时自动升级修复策略而非无限回路重试。

#### Scenario: 问题停滞
- **WHEN** 同一问题签名连续两轮仍存在
- **THEN** 自动升级到下一层修复策略（最小补丁→桥接补丁→局部重写→受限重写）
- **AND** 不回退到无差别全量循环路径

#### Scenario: 达到总轮次预算
- **WHEN** 自动修复达到总轮次上限
- **THEN** 系统输出最佳候选版本并结束本轮自动流程

### Requirement: 定点修复后的全章一致性复核
系统 SHALL 在定点修复后执行全章一致性与通顺性复核，确保局部修复不引入全局退化。

#### Scenario: 局部修复后复核
- **WHEN** 定点修复完成
- **THEN** 执行全章复核（人物状态、时空连续、段落衔接、叙事语气）
- **AND** 若新增问题高于阈值则回滚该候选并自动换策略

## MODIFIED Requirements
### Requirement: 逻辑放行门槛
系统原有“仅拦截 critical”的逻辑改为：`critical==0 && blocking_major==0 && scan_error==false` 才可进入后续阶段。

### Requirement: 修复后流转路径
修复成功后优先进入快速逻辑复检，而非直接回到全量评审，以降低状态振荡和重复失败。

## REMOVED Requirements
### Requirement: 扫描异常按空结果处理
**Reason**: 会误导上层决策，制造“检查通过但无产出”的假象。
**Migration**: 改为返回显式错误状态，并纳入阻断条件与自动修复决策。
