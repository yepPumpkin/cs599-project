def generate_report(state: dict) -> str:
    mission = state.get("mission_plan", {})
    safety = state.get("safety_result", {})
    target_lines = "\n".join(f"- {p['label']}（{p['id']}）" for p in state.get("selected_targets", []) if p["id"] != "start") or "- 无"
    check_lines = "\n".join(f"- {'通过' if c['passed'] else '未通过'}：{c['name']}，{c['detail']}" for c in safety.get("checks", []))
    log_lines = "\n".join(f"- [{log.get('agent')}] {log.get('message')}" for log in state.get("tool_logs", []))
    metrics = state.get("route_metrics", {})
    trace = state.get("source_trace", {})
    flight = state.get("flight_params", {})
    llm_calls = state.get("llm_trace", [])
    llm_lines = "\n".join(
        f"- {call.get('stage')}：{call.get('provider')}/{call.get('model')}，模式={'fallback' if call.get('fallback') else 'live'}，请求 ID={call.get('request_id') or '-'}，耗时={call.get('latency_ms') or '-'} ms"
        for call in llm_calls) or "- 未记录模型调用"
    recommendation = "航线通过规则校验，可在人工确认现场环境后下发至飞控平台。" if safety.get("safe") else "航线未通过规则校验，禁止下发，需人工调整任务约束。"
    return f"""# 无人机巡检任务规划报告

## 1. 任务理解结果
- 任务类型：{mission.get('mission_type', '电力巡检')}
- 目标标识：{', '.join(mission.get('targets', []))}
- 返航要求：{'是' if mission.get('must_return_home') else '否'}
- 任务高度：{flight.get('altitude_m', '未设置')} m
- 巡航速度：{flight.get('speed_mps', '未设置')} m/s
- 返航电量阈值：{flight.get('reserve_battery_pct', '未设置')}%
- Agent 执行模式：{state.get('execution_mode', 'unknown')}

### 大模型调用证据
{llm_lines}

## 2. 巡检目标列表
{target_lines}

## 3. 航线规划结果
- 访问顺序：{' -> '.join(state.get('route_order', []))}
- 路径长度：{state.get('total_distance', 0):.2f}
- 航点数量：{len(state.get('route_path', []))}
- 规划后端：{state.get('planner_backend', 'local fallback')}
- TSP 初始/优化距离：{metrics.get('seed_distance', 0)} / {metrics.get('tsp_distance', 0)}
- A* 绕障航段/扩展节点：{metrics.get('astar_segments', 0)} / {metrics.get('astar_expanded_nodes', 0)}
- 算法来源：{trace.get('repository', 'local')} @ {trace.get('revision', 'n/a')[:8]}（{trace.get('license', 'n/a')}）

## 4. 安全检查结果
- 风险等级：{safety.get('risk_level', 'unknown')}
{check_lines}

## 5. 工具调用日志
{log_lines}

## 6. 最终飞行建议
{recommendation}
"""
