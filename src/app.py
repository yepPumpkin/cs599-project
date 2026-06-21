from datetime import datetime
from html import escape
from pathlib import Path
import hashlib
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from src.agent.graph import run_mission
from src.tools.llm_adapter import get_llm_status

STANDARD_MISSION = "请从起降点出发，巡检配电房、变压器和光伏板区域，避开建筑物禁飞区，完成后返回起点。"
FULL_MISSION = "请规划全域巡检航线，依次检查配电房、变压器、光伏板区域和停车场，避开建筑物，最后返航。"
SCENE = ROOT / "docs/images/sample_scene.png"
llm_status = get_llm_status()

st.set_page_config(page_title="SkyPatrol Mission Control", page_icon="SP", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
    .stApp {background: linear-gradient(145deg, #071014 0%, #0c171b 55%, #101d20 100%); color: #e4efeb;}
    [data-testid="stSidebar"] {background: #081216; border-right: 1px solid #203237;}
    [data-testid="stHeader"] {background: transparent;}
    h1, h2, h3 {letter-spacing: -.02em;}
    .block-container {padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1600px;}
    .console-head {display:flex; justify-content:space-between; align-items:center; padding:18px 22px;
        border:1px solid #284047; border-radius:12px; background:linear-gradient(90deg,#0d1c21,#10272a); margin-bottom:16px;}
    .eyebrow {font-size:11px; color:#55e7c3; letter-spacing:.16em; font-weight:700;}
    .console-title {font-size:26px; font-weight:720; color:#f0f7f4; margin-top:3px;}
    .status-chip {font-size:11px; color:#8ff5db; border:1px solid #2d8f79; background:#0c2b25;
        padding:7px 11px; border-radius:999px; white-space:nowrap;}
    .panel {border:1px solid #263a40; border-radius:12px; padding:15px 17px; background:#0c181d; margin-bottom:10px;}
    .panel-kicker {font-size:10px; letter-spacing:.13em; color:#789096; text-transform:uppercase;}
    .panel-value {font-size:17px; color:#edf7f3; font-weight:650; margin-top:4px;}
    .panel-note {font-size:12px; color:#8fa4a8; margin-top:4px; line-height:1.45;}
    .trace-row {display:grid; grid-template-columns:30px 155px 1fr 74px; gap:10px; align-items:center;
        border-bottom:1px solid #1d3035; padding:11px 4px; font-size:13px;}
    .trace-index {width:24px;height:24px;border:1px solid #39b99b;border-radius:50%;display:grid;place-items:center;color:#67eccb;font-size:10px;}
    .trace-agent {font-weight:650;color:#d9e8e4}.trace-message {color:#9fb2b5}.trace-ok {color:#64e7c6;font-size:10px;letter-spacing:.08em;}
    div[data-testid="stMetric"] {background:#0c191d;border:1px solid #263b40;padding:12px 14px;border-radius:10px;}
    div[data-testid="stMetricValue"] {color:#f0f7f4; font-size:24px;}
    .stButton > button {border-radius:8px; border:1px solid #2c8d79; font-weight:650;}
    .stButton > button[kind="primary"] {background:linear-gradient(90deg,#178a72,#1aad8d); color:white;}
    [data-baseweb="tab-list"] {gap:8px;} [data-baseweb="tab"] {background:#0b171b;border-radius:8px;padding:8px 16px;}
    .truth-note {border-left:3px solid #d9a441;background:#241f12;padding:10px 13px;color:#d9c89b;font-size:12px;border-radius:4px;}
</style>
""", unsafe_allow_html=True)


def set_mission(text):
    st.session_state.mission_text = text


with st.sidebar:
    st.markdown("<div class='eyebrow'>SKYPATROL / OPS</div><h2 style='margin-top:4px'>任务配置</h2>", unsafe_allow_html=True)
    st.caption("电力设施巡检规划控制台")
    st.divider()
    st.selectbox("作业场景", ["EP-2026-01 · 变电站数字孪生"])
    profile = st.selectbox("飞行策略", ["安全优先", "路径优先", "人工复核模式"])
    altitude = st.slider("任务高度 / m", 30, 120, 60, 5)
    speed = st.slider("巡航速度 / m·s⁻¹", 2, 15, 8)
    reserve = st.slider("返航电量阈值 / %", 15, 45, 25, 5)
    st.divider()
    st.markdown("**模型与算法后端**")
    if llm_status["configured"]:
        model_label = f"{llm_status['provider']} / {llm_status['model']}"
        st.warning(f"检测到 Key（启动任务时验证）\n\n{model_label}")
        if llm_status["vision_available"]:
            st.caption(f"文本理解：待验证 · 图像理解：{llm_status.get('vision_provider')}/{llm_status.get('vision_model')} 待验证")
        else:
            st.caption(f"文本理解：待验证 · 图像理解：不可用（{llm_status.get('vision_reason')}）")
    else:
        st.error("FALLBACK ONLY · 未检测到 API Key")
        st.caption("复制 `.env.example` 为 `.env` 并填写 Key，然后重启页面。")
    st.caption("路径后端：UAV-VLPA compatible\n\n2-opt TSP + A* visibility graph")
    st.divider()
    st.caption("场景数据：离线预标注数字孪生\n\n飞控链路：未连接（规划演示模式）")

st.markdown("""
<div class="console-head">
  <div><div class="eyebrow">ELECTRIC INSPECTION MISSION CONTROL</div>
  <div class="console-title">SkyPatrol Agent · 航线规划与安全决策</div></div>
  <div class="status-chip">● SYSTEM NOMINAL &nbsp; | &nbsp; {"KEY DETECTED" if llm_status["configured"] else "FALLBACK ONLY"}</div>
</div>
""", unsafe_allow_html=True)

scene_col, task_col = st.columns([1.45, 1], gap="large")
with scene_col:
    st.markdown("#### 场景态势 · EP-2026-01")
    uploaded = st.file_uploader("上传巡检场景图（OpenAI 视觉模型将真实分析）", type=["png", "jpg", "jpeg"])
    active_scene = SCENE
    if uploaded is not None:
        payload = uploaded.getvalue()
        upload_dir = ROOT / ".runtime/uploads"; upload_dir.mkdir(parents=True, exist_ok=True)
        suffix = Path(uploaded.name).suffix.lower() or ".png"
        active_scene = upload_dir / f"{hashlib.sha256(payload).hexdigest()[:16]}{suffix}"
        active_scene.write_bytes(payload)
        st.image(payload, width="stretch")
        st.markdown("<div class='truth-note'>已上传用户场景。配置 OpenAI Key 时，Vision Agent 会读取这张图片并将识别坐标实际用于 TSP/A*；否则将明确降级为预标注坐标。</div>", unsafe_allow_html=True)
    else:
        if SCENE.exists():
            st.image(str(SCENE), width="stretch")
        st.markdown("<div class='truth-note'>内置数字孪生场景。配置 OpenAI Key 后，视觉模型同样会真实读取此图；未配置时才使用预标注点库。</div>", unsafe_allow_html=True)

with task_col:
    st.markdown("#### 任务指令")
    quick_a, quick_b = st.columns(2)
    quick_a.button("载入标准巡检", width="stretch", on_click=set_mission, args=(STANDARD_MISSION,))
    quick_b.button("载入全域巡检", width="stretch", on_click=set_mission, args=(FULL_MISSION,))
    if "mission_text" not in st.session_state:
        st.session_state.mission_text = STANDARD_MISSION
    mission = st.text_area("自然语言任务", key="mission_text", height=145, label_visibility="collapsed")
    st.markdown(f"""
    <div class="panel"><div class="panel-kicker">FLIGHT PROFILE</div>
    <div class="panel-value">{escape(profile)} · {altitude} m · {speed} m/s</div>
    <div class="panel-note">返航电量阈值 {reserve}% · 最大航程 1200 · 最小障碍物净空 20</div></div>
    """, unsafe_allow_html=True)
    launch = st.button("执行任务解析与航线规划", type="primary", width="stretch")
    st.caption("输出仅用于任务规划与课程演示，真实飞行前必须经持证人员审批。")

if launch:
    if not mission.strip():
        st.warning("请先输入巡检任务。")
    else:
        with st.spinner("LLM Planner、Vision、Route 与 Safety Agent 正在协同计算..."):
            try:
                params = {"profile": profile, "altitude_m": altitude, "speed_mps": speed, "reserve_battery_pct": reserve}
                st.session_state.result = run_mission(mission, str(active_scene), params)
                st.session_state.mission_id = f"SP-{datetime.now():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"
                st.session_state.planned_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            except Exception as exc:
                st.session_state.pop("result", None)
                st.error(f"任务执行中止：{exc}")

result = st.session_state.get("result")
if not result:
    st.markdown("<div class='panel' style='text-align:center;padding:28px'><div class='panel-kicker'>MISSION QUEUE</div><div class='panel-value'>等待任务规划</div><div class='panel-note'>选择示例任务或输入自然语言指令，然后启动 Agent 工作流。</div></div>", unsafe_allow_html=True)
    st.stop()

safety = result["safety_result"]
metrics = result.get("route_metrics", {})
estimated_seconds = result["total_distance"] / max(speed, 1)
mission_id = st.session_state.get("mission_id", "SP-DEMO")

st.markdown(f"#### 任务结果 · `{mission_id}`")
m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("规划航程", f"{result['total_distance']:.1f}", "map units")
m2.metric("预计飞行时间", f"{estimated_seconds / 60:.1f} min")
m3.metric("任务航点", len(result["route_path"]))
m4.metric("A* 绕障航段", metrics.get("astar_segments", 0))
m5.metric("安全等级", safety.get("risk_level", "unknown").upper())
mode = result.get("execution_mode", "UNKNOWN")
if mode == "LIVE_MULTIMODAL":
    st.success("本次任务由真实语言模型 + 视觉模型驱动；模型识别坐标已进入路线规划。")
elif mode == "LIVE_LLM":
    st.warning("本次任务使用真实语言模型解析文本，但视觉定位发生降级。")
else:
    st.error("本次任务为 OFFLINE_FALLBACK，没有发生真实大模型调用。")

route_tab, trace_tab, safety_tab, report_tab = st.tabs(["态势与航线", "Agent 执行链", "安全审计", "任务报告"])
with route_tab:
    map_col, detail_col = st.columns([1.55, .75], gap="large")
    with map_col:
        st.image(result["output_image_path"], width="stretch")
    with detail_col:
        verdict = "可进入人工审批" if safety["safe"] else "禁止下发"
        verdict_color = "#54e0bd" if safety["safe"] else "#ff6b76"
        st.markdown(f"""
        <div class="panel"><div class="panel-kicker">MISSION VERDICT</div>
        <div class="panel-value" style="color:{verdict_color}">{verdict}</div>
        <div class="panel-note">规划时间：{st.session_state.get('planned_at', '-')}<br>后端：2-opt TSP + A*<br>重规划：{result.get('replan_count', 0)} / 2</div></div>
        <div class="panel"><div class="panel-kicker">ROUTE OPTIMIZATION</div>
        <div class="panel-value">{metrics.get('seed_distance', 0)} → {metrics.get('tsp_distance', 0)}</div>
        <div class="panel-note">2-opt {metrics.get('two_opt_passes', 0)} 轮 · A* 扩展 {metrics.get('astar_expanded_nodes', 0)} 节点 · 绕行点 {metrics.get('detour_waypoints', 0)}</div></div>
        """, unsafe_allow_html=True)
        st.caption(f"来源追踪：Sautenich/UAV-VLPA @ {result.get('source_trace', {}).get('revision', '')[:8]} · MIT")
    waypoint_rows = []
    for index, point in enumerate(result["route_path"]):
        waypoint_rows.append({"WP": f"WP-{index:02d}", "动作": "绕障转向" if point.get("type") == "astar_detour" else "目标巡检",
                              "目标": point.get("id", "A* detour"), "X": point["x"], "Y": point["y"], "高度/m": altitude})
    st.dataframe(waypoint_rows, width="stretch", hide_index=True)

with trace_tab:
    st.caption("每个节点均向 MissionState 写入结构化工具调用日志。")
    st.markdown("##### 模型调用证据")
    llm_rows = []
    for call in result.get("llm_trace", []):
        usage = call.get("usage", {}) or {}
        llm_rows.append({"阶段": call.get("stage"), "供应商": call.get("provider"), "模型": call.get("model"),
                         "请求 ID": call.get("request_id") or "-", "耗时/ms": call.get("latency_ms") or "-",
                         "Token": usage.get("total_tokens") or usage.get("input_tokens") or "-",
                         "模式": "FALLBACK" if call.get("fallback") else "LIVE"})
    st.dataframe(llm_rows, width="stretch", hide_index=True)
    st.markdown("##### Agent / Tool 执行链")
    for index, log in enumerate(result["tool_logs"], 1):
        status = "DONE" if log.get("status") == "success" else "CHECK"
        st.markdown(f"""<div class="trace-row"><div class="trace-index">{index:02d}</div>
        <div class="trace-agent">{escape(str(log.get('agent')))}</div>
        <div class="trace-message">{escape(str(log.get('message')))}</div>
        <div class="trace-ok">{status}</div></div>""", unsafe_allow_html=True)

with safety_tab:
    if safety["safe"]:
        st.success("所有阻断型安全规则通过。任务仍需现场人员完成最终审批。")
    else:
        st.error("存在阻断型安全规则失败，当前路线禁止下发。")
    audit_rows = []
    for check in safety["checks"]:
        audit_rows.append({"结果": "通过" if check["passed"] else ("需审批" if check.get("advisory") else "失败"),
                           "规则": check["name"], "判定依据": check["detail"], "类型": "提示" if check.get("advisory") else "阻断"})
    st.dataframe(audit_rows, width="stretch", hide_index=True)
    for warning in safety.get("warnings", []):
        st.warning(warning)
    st.markdown(f"最小障碍物净空：`{safety.get('minimum_obstacle_clearance')}` · 人工审批：`{'需要' if safety.get('requires_manual_approval') else '不需要'}`")

with report_tab:
    st.markdown(result["final_report"])
    st.download_button("导出 Markdown 任务报告", result["final_report"], f"{mission_id}_report.md", "text/markdown", width="stretch")
