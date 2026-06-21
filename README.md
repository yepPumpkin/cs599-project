# SkyPatrol Agent

## 项目简介
SkyPatrol Agent 是面向电力巡检场景的视觉语言无人机航线规划与安全决策系统。项目基于 [UAV-VLPA](https://github.com/Sautenich/UAV-VLPA) 的“VLM 定位 + TSP 优化 + A* 避障”路线做领域化改造，增加 LangGraph Agent 编排、企业安全规则、离线降级和可解释报告。系统只提供上层任务规划，不直接控制真实无人机。

配置 API Key 后，Planner Agent 会真实调用 OpenAI 或 DeepSeek 完成结构化任务理解；使用 OpenAI 时，Vision Agent 会把上传图片作为多模态输入，识别设施与障碍物坐标，并让这些坐标实际进入 TSP/A*。没有 Key 时系统会醒目标记 `OFFLINE_FALLBACK`，不会伪装成模型调用。

## 项目方向
方向一：Agentic AI 原生开发。

## 核心功能
- 自然语言巡检任务解析与离线 fallback
- OpenAI Responses API / DeepSeek 真实结构化任务解析
- OpenAI 多模态图片分析与 VLM 坐标映射
- 巡检目标点选择、UAV-VLPA 风格 2-opt TSP 与可见图 A* 禁飞区绕行
- 航程、航点、返航、禁飞区和人工审批规则校验
- 安全失败最多两次重规划
- 路线图、工具调用日志和 Markdown 报告生成

## 技术栈
- AI IDE：Codex / Trae CN
- LLM：可选，MVP 默认离线规则
- Agent 框架：LangGraph（缺失时自动使用函数式执行器）
- 前端：Streamlit；路径规划：TSP 最近邻种子 + 2-opt / A* 可见图；数据：JSON；测试：pytest

## 系统架构
Planner Agent 将任务转为结构化状态，Target Tool 查询场景点库，Route Tool 执行 2-opt TSP 与 A*，Safety Agent 读取规则知识库并条件重规划，Report Agent 汇总状态与日志。详见 `docs/architecture.md` 和 `docs/uav_vlpa_adaptation.md`。

## 目录结构
`src/` 是应用与工具代码，`specs/` 是 SDD 规格，`docs/` 是报告和演示材料，`tests/` 是自动化测试。

## 环境搭建与运行
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
streamlit run src/app.py
```

编辑 `.env`：

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=你的真实Key
OPENAI_MODEL=gpt-4.1-mini
OPENAI_VISION_MODEL=gpt-4.1-mini
LLM_REQUIRED=true
ENABLE_VISION_ANALYSIS=true
VISION_REQUIRED=true
```

执行模式：`LIVE_MULTIMODAL` 表示文本与图片均由真实模型处理；`LIVE_LLM` 表示真实文本模型成功但视觉降级；`OFFLINE_FALLBACK` 表示没有发生真实模型调用。答辩建议开启两个 `REQUIRED` 开关，调用失败时直接停止。

配置后先验证真实连接：

```bash
python -m src.check_llm
python -m src.check_llm --vision
```

命令会打印真实请求 ID、耗时和 token 用量，但不会打印 API Key。

## 测试方式
```bash
pytest -q
python -m src.evaluation
```


