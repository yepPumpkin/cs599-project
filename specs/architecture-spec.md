# Architecture Spec

## 1. 总体架构
自然语言任务与场景图经 LLM Planner Agent、Vision Agent、Target Tool、Route Tool、Safety Agent、Report Agent 形成闭环。JSON 场景点库和安全规则库承担轻量记忆。

## 2. Agent 状态
`MissionState` 保存用户输入、任务结构、视觉结果、LLM 调用证据、执行模式、目标、障碍物、路线、安全结果、日志和报告。节点只通过状态传递数据。

## 3. 工作流节点
`parse_mission_node -> analyze_scene_node -> select_targets_node -> plan_route_node -> check_safety_node`。前两个节点分别真实调用文本模型和视觉模型；安全通过进入报告节点，否则重规划后复检，最多两次。

## 4. 工具设计
`llm_adapter` 封装 OpenAI Responses API 与 DeepSeek，并用 Pydantic 约束输出；`target_selector` 查询点库；`vlpa_adapter` 实现 TSP 2-opt 与 A*；`safety_checker` 执行确定性规则；`report_generator` 生成审计报告。

## 5. 条件分支与降级
LangGraph 可用时编译状态图；框架不兼容时使用相同节点的 `FallbackWorkflow`。`LLM_REQUIRED`/`VISION_REQUIRED` 为 true 时模型失败直接终止；否则明确记录 fallback。

## 6. 可观测性
每个节点向 `tool_logs` 追加动作记录，真实模型调用另写入 `llm_trace`，包括供应商、模型、请求 ID、耗时、token 与 fallback 标志。
