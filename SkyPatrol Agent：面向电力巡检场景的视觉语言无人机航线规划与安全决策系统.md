你现在需要把当前无人机视觉语言航线规划相关代码，整理并改造成《企业级应用软件设计与开发》课程期末大作业项目。

项目最终名称：

# SkyPatrol Agent：面向电力巡检场景的视觉语言无人机航线规划与安全决策系统

请严格按照下面要求完成。目标不是大规模重写算法，也不是训练模型，而是基于当前能找到的代码，完成一个能演示、能提交、符合课程要求的 Agentic AI 项目。

------

# 一、课程大作业核心要求

课程要求期末项目二选一，本项目选择：

```
方向一：Agentic AI 原生开发
```

本项目需要体现以下技术要素：

1. SDD 规格驱动开发；
2. 工具调用 / Function Calling；
3. LangGraph 状态管理与多步骤推理；
4. 多 Agent / 多节点协作；
5. 简单记忆机制，例如安全规则库、历史任务记录；
6. 可观测性与评估，例如工具调用日志、测试集、路径长度、安全规则通过率。

最终提交方式：

```
GitHub 仓库是唯一电子版交付物，不通过邮件提交。
```

仓库名称必须是：

```
cs599-project
```

如果仓库是 Private，必须添加老师 GitHub 账号：

```
qxr777
```

作为 Collaborator。

如果仓库是 Public，需要保留或添加 LICENSE 文件。

最终报告必须放在：

```
docs/CS599_大作业报告.pdf
```

报告 PDF 需要有可用的目录导航 / 书签。Codex 不一定能直接生成带书签 PDF，但至少需要先生成完整 Markdown / Word 报告草稿和目录结构，方便后续导出 PDF。

------

# 二、项目定位

项目名称：

```
SkyPatrol Agent：面向电力巡检场景的视觉语言无人机航线规划与安全决策系统
```

项目简介：

本项目面向企业级电力巡检中的无人机任务规划需求，构建一个基于视觉语言理解与工具调用的 Agentic AI 系统。系统接收自然语言巡检任务和园区/变电站场景图像，自动完成任务解析、巡检目标选择、航点排序、避障路径规划、安全规则校验和任务报告生成，实现从“自然语言任务”到“可执行巡检航线方案”的智能闭环。

系统不直接控制真实无人机底层飞控，只输出经过安全规则校验的航点序列、路径可视化结果和巡检任务报告，可作为 DJI MSDK、Mission Planner 或企业无人机巡检平台的上层任务规划模块。

项目核心不是重新发明底层路径规划算法，而是把已有视觉语言航线规划、TSP、A* 等能力封装为一个符合课程要求的 Agentic AI 工作流。

------

# 三、总体工作原则

请先保证最低可运行版本，不要一开始做复杂真实 VLM 或真实无人机接口。

最低闭环必须跑通：

```
自然语言任务输入
    ↓
任务解析
    ↓
巡检目标点选择
    ↓
路径规划
    ↓
安全校验
    ↓
路线图生成
    ↓
任务报告生成
```

如果原项目中已有 TSP、A*、VLM、坐标解析等代码，请尽量复用。
如果原项目代码调用复杂或依赖 API，请做 fallback，保证系统离线也能演示。

不要硬编码 API Key。
不要让系统必须联网才能演示。
不要直接控制真实无人机。
不要删除原项目 LICENSE。
如果使用了开源代码或参考项目，需要在 README 的“参考与致谢”中说明。

------

# 四、最终仓库结构

请整理为如下结构：

```
cs599-project/
├── docs/
│   ├── CS599_大作业报告.md
│   ├── CS599_大作业报告.pdf
│   ├── architecture.md
│   ├── demo_notes.md
│   ├── demo_script.md
│   ├── images/
│   │   ├── sample_scene.png
│   │   ├── route_result.png
│   │   ├── architecture.png
│   │   └── workflow.png
│   └── demo.mp4                # 可选，没有就先占位说明
├── specs/
│   ├── product-spec.md
│   ├── architecture-spec.md
│   └── api-spec.md
├── src/
│   ├── app.py
│   ├── agent/
│   │   ├── graph.py
│   │   ├── state.py
│   │   └── prompts.py
│   ├── tools/
│   │   ├── vlpa_adapter.py
│   │   ├── target_selector.py
│   │   ├── route_planner.py
│   │   ├── safety_checker.py
│   │   └── report_generator.py
│   └── data/
│       ├── electric_patrol_points.json
│       ├── safety_rules.json
│       └── sample_missions.json
├── tests/
│   └── test_sky_patrol.py
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── LICENSE
└── docker-compose.yml          # 可选
```

如果当前仓库已有核心算法目录，例如 pathplan、tsp_only、benchmark 数据等，请保留，不要删除。新增 `src/`、`specs/`、`docs/`、`tests/` 即可。

------

# 五、核心 Agent 工作流

请使用 LangGraph 实现一个多节点工作流。如果 LangGraph 兼容性有问题，请实现函数式 fallback，但代码和文档仍按 Agent 工作流组织。

工作流节点：

```
parse_mission_node
    ↓
select_targets_node
    ↓
plan_route_node
    ↓
check_safety_node
    ↓
条件分支：
    safe == true  → generate_report_node
    safe == false → replan_route_node → check_safety_node
```

最多重规划 2 次，避免死循环。

Agent 节点职责：

1. `parse_mission_node`：解析自然语言任务，得到巡检目标、约束和返航要求。
2. `select_targets_node`：根据任务选择对应巡检目标点。
3. `plan_route_node`：调用 TSP / A* 或 fallback 路径规划工具生成航线。
4. `check_safety_node`：检查最大航程、航点数量、禁飞区、返航点等安全规则。
5. `replan_route_node`：安全失败时尝试重新规划。
6. `generate_report_node`：生成任务报告。

------

# 六、Agent 状态设计

在 `src/agent/state.py` 中定义 MissionState。

建议：

```
from typing import TypedDict, List, Dict, Any, Optional

class MissionState(TypedDict, total=False):
    user_input: str
    scene_image_path: Optional[str]

    mission_plan: Dict[str, Any]
    selected_targets: List[Dict[str, Any]]
    obstacles: List[Dict[str, Any]]

    route_order: List[str]
    route_points: List[Dict[str, Any]]
    route_path: List[Dict[str, Any]]
    total_distance: float

    safety_result: Dict[str, Any]
    need_replan: bool
    replan_count: int

    tool_logs: List[Dict[str, Any]]
    final_report: str
    output_image_path: Optional[str]
```

每个节点都要追加 `tool_logs`，用于页面展示和报告中的可观测性说明。

------

# 七、任务解析模块

在 `src/agent/prompts.py` 中定义任务解析 Prompt。
在 `parse_mission_node` 中实现解析逻辑。

如果存在 LLM API Key，可以调用 LLM。
如果没有 API Key 或调用失败，必须使用规则 fallback。

输入示例：

```
请规划一条无人机巡检路线，从起点出发，依次检查配电房、变压器、光伏板区域和停车场，避开建筑物，最后返回起点。
```

解析结果示例：

```
{
  "mission_type": "电力巡检",
  "targets": ["配电房", "变压器", "光伏板区域", "停车场"],
  "constraints": ["避开建筑物", "返回起点", "路径尽量短"],
  "must_return_home": true,
  "avoid_obstacles": true,
  "need_safety_check": true,
  "need_report": true
}
```

fallback 规则：

```
出现“配电房” → power_room
出现“变压器” → transformer
出现“光伏板”或“光伏区域” → solar_panel
出现“停车场” → parking_lot
出现“避开建筑物” → avoid_obstacles = true
出现“返回起点”或“返航” → must_return_home = true
```

------

# 八、预设巡检点数据

创建 `src/data/electric_patrol_points.json`：

```
{
  "scene_name": "electric_patrol_demo",
  "image": "docs/images/sample_scene.png",
  "points": {
    "start": {
      "label": "起点",
      "aliases": ["起点", "出发点", "home"],
      "coord": [50, 50],
      "type": "home"
    },
    "power_room": {
      "label": "配电房",
      "aliases": ["配电房", "电房", "power room"],
      "coord": [180, 120],
      "type": "inspection_target"
    },
    "transformer": {
      "label": "变压器",
      "aliases": ["变压器", "transformer"],
      "coord": [300, 210],
      "type": "inspection_target"
    },
    "solar_panel": {
      "label": "光伏板区域",
      "aliases": ["光伏板", "光伏区域", "solar panel"],
      "coord": [460, 360],
      "type": "inspection_target"
    },
    "parking_lot": {
      "label": "停车场",
      "aliases": ["停车场", "parking lot"],
      "coord": [600, 180],
      "type": "inspection_target"
    }
  },
  "obstacles": [
    {
      "id": "building_area",
      "label": "建筑物禁飞区",
      "polygon": [[240, 100], [360, 100], [360, 190], [240, 190]]
    }
  ]
}
```

如果没有 `docs/images/sample_scene.png`，请用 Python 和 matplotlib 自动生成一张简单场景图，标出起点、配电房、变压器、光伏板、停车场和建筑物禁飞区。

------

# 九、安全规则数据

创建 `src/data/safety_rules.json`：

```
{
  "max_waypoints": 8,
  "max_total_distance": 1200,
  "must_return_home": true,
  "manual_approval_distance": 1000,
  "min_obstacle_distance": 20,
  "max_replan_count": 2
}
```

该文件作为系统的简单记忆机制 / 规则知识库。

------

# 十、工具模块实现要求

## 1. target_selector.py

实现：

```
def select_targets(mission_plan: dict, patrol_points_path: str) -> dict:
    ...
```

要求：

- 根据 mission_plan 中的 targets 选择对应目标点；
- 起点必须放在开头；
- 如果 `must_return_home = true`，末尾添加起点；
- 如果目标不存在，记录 warning，不要直接崩溃；
- 返回 selected_targets、obstacles、warnings、tool_log。

------

## 2. route_planner.py

实现：

```
def plan_route(selected_targets: list, obstacles: list = None, output_path: str = "docs/images/route_result.png") -> dict:
    ...
```

要求：

- 优先封装原项目已有 TSP / A* 代码；
- 如果原代码调用失败，使用 fallback：
  - 欧氏距离计算；
  - 最近邻排序；
  - 直线路径连接；
  - 如果路径穿过障碍物 polygon，则插入简单绕行点；
- 输出 route_order、route_points、route_path、total_distance；
- 生成路线图并保存到 `docs/images/route_result.png`；
- 返回 tool_log。

------

## 3. safety_checker.py

实现：

```
def check_safety(route_result: dict, safety_rules_path: str, obstacles: list) -> dict:
    ...
```

检查项：

- 航点数量是否超过 max_waypoints；
- 总路径长度是否超过 max_total_distance；
- 是否返回起点；
- 是否穿越禁飞区；
- 是否触发人工审批距离；
- 是否需要重新规划。

输出示例：

```
{
  "safe": true,
  "need_replan": false,
  "risk_level": "low",
  "checks": [
    {"name": "航点数量检查", "passed": true, "detail": "6 <= 8"},
    {"name": "最大航程检查", "passed": true, "detail": "850.3 <= 1200"},
    {"name": "返航检查", "passed": true, "detail": "路径已返回起点"},
    {"name": "禁飞区检查", "passed": true, "detail": "未穿越禁飞区"}
  ],
  "warnings": []
}
```

------

## 4. report_generator.py

实现：

```
def generate_report(state: dict) -> str:
    ...
```

生成 Markdown 报告，至少包含：

```
# 无人机巡检任务规划报告

## 1. 任务理解结果
## 2. 巡检目标列表
## 3. 航线规划结果
## 4. 安全检查结果
## 5. 工具调用日志
## 6. 最终飞行建议
```

如果 LLM 可用，可以用 LLM 润色。
如果 LLM 不可用，必须使用模板生成。

------

## 5. vlpa_adapter.py

该文件用于封装原项目能力。

实现：

```
def call_original_tsp(points: list):
    ...

def call_original_astar(points: list, obstacles: list):
    ...

def call_original_vlm_or_fallback(image_path: str, query: str):
    ...
```

要求：

- 不要强依赖原项目必须能完整跑通；
- 捕获异常；
- 原始调用失败时 fallback；
- 不要因为 API Key 缺失导致系统无法演示；
- 所有异常写入 tool_logs。

------

# 十一、Streamlit 演示页面

创建 `src/app.py`。

运行命令：

```
streamlit run src/app.py
```

页面标题：

```
SkyPatrol Agent：无人机巡检航线规划与安全决策系统
```

页面内容：

1. 项目简介；
2. 自然语言任务输入框；
3. 示例任务按钮；
4. 场景图展示；
5. “生成巡检航线”按钮；
6. Agent 执行步骤日志；
7. 航点表；
8. 路线图；
9. 安全检查结果；
10. Markdown 任务报告。

示例任务：

```
请规划一条无人机巡检路线，从起点出发，依次检查配电房、变压器、光伏板区域和停车场，避开建筑物，最后返回起点。
```

页面必须展示 Agent 的工具调用过程，例如：

```
[Planner Agent] 已解析巡检目标：配电房、变压器、光伏板区域、停车场
[Target Tool] 已选择 4 个巡检目标点
[Route Tool] 已完成航点排序与路径规划
[Safety Agent] 已完成安全规则校验
[Report Agent] 已生成任务报告
```

------

# 十二、README.md 要求

重写 README.md，必须包含：

```
# SkyPatrol Agent

## 项目简介
说明项目是什么、解决什么问题。

## 项目方向
方向一：Agentic AI 原生开发

## 核心功能
- 自然语言巡检任务解析
- 巡检目标点选择
- 航点排序与避障路径规划
- 安全规则校验
- 失败重规划
- 任务报告生成

## 技术栈
- AI IDE: Trae CN
- LLM: DeepSeek API / OpenAI API，可选
- Agent 框架: LangGraph
- 前端: Streamlit
- 路径规划: TSP / A*
- 数据存储: JSON
- 测试: pytest
- 容器: Docker，可选

## 系统架构
说明 Planner Agent、Target Tool、Route Tool、Safety Agent、Report Agent。

## 目录结构
解释 src、specs、docs、tests。

## 环境搭建
1. 创建虚拟环境
2. 安装 requirements
3. 配置 .env
4. 启动 Streamlit

## 运行方式
streamlit run src/app.py

## 测试方式
pytest

## 项目状态
- [x] Proposal
- [x] MVP
- [x] Final

## 参考与致谢
说明参考了开源无人机视觉语言航线规划项目的设计思想和路径规划组件，并在此基础上进行了电力巡检场景改造、Agent 工作流封装、安全规则校验、任务报告生成和测试评估。
```

注意：

- 不要硬编码 API Key；
- 提供 `.env.example`；
- `.gitignore` 中必须包含 `.env`、`__pycache__`、`.venv`、`venv`、`.idea`、`node_modules` 等；
- README 中必须说明外部代码或开源参考，符合课程学术纪律要求。

------

# 十三、Specs 文档

## 1. specs/product-spec.md

内容包括：

```
# Product Spec

## 1. 产品目标
SkyPatrol Agent 面向电力巡检场景，为运维人员提供自然语言驱动的无人机巡检任务规划能力。

## 2. 用户角色
- 电力运维人员
- 无人机巡检任务管理员
- 企业巡检平台开发人员

## 3. 核心需求
- 用户能够用自然语言描述巡检目标；
- 系统能够选择对应巡检点；
- 系统能够生成航线路径；
- 系统能够检查安全规则；
- 系统能够输出可解释报告。

## 4. 验收标准
- 能解析至少 4 类巡检目标；
- 能生成包含起点和返航点的路径；
- 能避开建筑物禁飞区；
- 能输出航点表、路线图和任务报告；
- 能记录工具调用过程。
```

## 2. specs/architecture-spec.md

内容包括：

```
# Architecture Spec

## 1. 总体架构
自然语言任务 + 场景图像 → Planner Agent → Target Tool → Route Tool → Safety Agent → Report Agent

## 2. Agent 状态
说明 MissionState 字段。

## 3. 工作流节点
- parse_mission_node
- select_targets_node
- plan_route_node
- check_safety_node
- replan_route_node
- generate_report_node

## 4. 工具设计
说明 target_selector、route_planner、safety_checker、report_generator。

## 5. 条件分支
说明安全失败后重新规划。

## 6. 可观测性
说明 tool_logs 和页面展示。
```

## 3. specs/api-spec.md

即使当前主要使用 Streamlit，也写未来可扩展 API：

```
# API Spec

## POST /api/mission/plan
输入自然语言任务和场景图路径，返回航线规划结果。

## GET /api/mission/{id}
查询历史任务。

## GET /api/mission/{id}/report
获取任务报告。
```

------

# 十四、报告草稿

创建：

```
docs/CS599_大作业报告.md
```

报告需要按照课程要求写七章：

```
封面页
目录

一、选题背景与设计思想
二、Specs 规格文档
三、系统架构与设计
四、关键实现与代码展示
五、测试与评估
六、系统升级与扩展
七、课程总结
```

封面必须包含：

```
课程名称：企业级应用软件设计与开发
项目名称：SkyPatrol Agent：面向电力巡检场景的视觉语言无人机航线规划与安全决策系统
方向：方向一：Agentic AI 原生开发
学号：
姓名：
专业：计算机技术 / 软件工程
指导教师：戚欣
提交日期：2026 年 6 月 22 日
```

报告重点写：

1. 为什么无人机电力巡检需要任务规划 Agent；
2. 为什么不能只靠大模型直接生成航线；
3. 为什么需要工具调用、路径规划和安全规则校验；
4. 系统如何通过 LangGraph 编排多节点 Agent 工作流；
5. 如何体现 SDD、Specs、Function Calling、状态管理和评估；
6. 测试结果如何证明系统可用。

报告中不要反复强调“基于某某开源项目改造”，主体写 SkyPatrol Agent 的设计和实现。
但 README 中必须保留参考与致谢，符合学术纪律。

------

# 十五、测试数据和测试代码

创建 `src/data/sample_missions.json`：

```
[
  {
    "name": "标准巡检任务",
    "input": "请从起点出发，巡检配电房、变压器和光伏板区域，避开建筑物，最后返回起点。",
    "expected_targets": ["power_room", "transformer", "solar_panel"],
    "must_return_home": true
  },
  {
    "name": "全目标巡检任务",
    "input": "请巡检配电房、变压器、光伏板区域和停车场，路径尽量短，并返回起点。",
    "expected_targets": ["power_room", "transformer", "solar_panel", "parking_lot"],
    "must_return_home": true
  },
  {
    "name": "无返航要求任务",
    "input": "请巡检配电房和变压器，路径尽量短。",
    "expected_targets": ["power_room", "transformer"],
    "must_return_home": false
  }
]
```

创建 `tests/test_sky_patrol.py`，至少测试：

1. 任务解析是否能识别目标；
2. 目标选择是否返回正确坐标；
3. 路径规划是否返回非空路线；
4. 安全检查是否返回 checks；
5. 完整 workflow 是否能生成 final_report；
6. 路线图是否能保存到 `docs/images/route_result.png`。

运行：

```
pytest
```

要求至少 3 个测试通过，最好全部通过。

------

# 十六、Demo 准备

创建 `docs/demo_script.md`，写 5 分钟演示流程：

```
1. 介绍项目背景：电力巡检无人机任务规划问题
2. 展示系统架构：Planner Agent → Target Tool → Route Tool → Safety Agent → Report Agent
3. 启动 Streamlit 页面
4. 输入示例任务
5. 展示 Agent 工具调用日志
6. 展示航点表和路线图
7. 展示安全检查结果
8. 展示最终任务报告
9. 总结创新点：Agent 工作流、工具调用、安全校验、可解释报告
```

创建 `docs/demo_notes.md`，说明如果 API 不可用，系统会使用 fallback 规则和预标注目标点完成演示。

------

# 十七、GitHub 提交要求

请确保最终项目符合：

```
仓库名：cs599-project
```

如果是 private 仓库，需要添加：

```
qxr777
```

为 Collaborator。

仓库最终至少包含：

```
README.md
src/
specs/
docs/
tests/
requirements.txt
.env.example
.gitignore
LICENSE
```

报告最终文件：

```
docs/CS599_大作业报告.pdf
```

如果暂时无法自动生成 PDF，请至少生成完整 Markdown 报告：

```
docs/CS599_大作业报告.md
```

并在 README 中说明如何导出 PDF。

------

# 十八、最低可交付标准

请优先保证以下内容：

1. `streamlit run src/app.py` 能启动；
2. 示例任务能一键生成结果；
3. 页面能显示 Agent 执行日志；
4. 能输出航点表；
5. 能生成路线图；
6. 能显示安全检查结果；
7. 能生成 Markdown 任务报告；
8. `pytest` 至少有 3 个测试通过；
9. README 完整；
10. `specs/product-spec.md`、`specs/architecture-spec.md`、`specs/api-spec.md` 存在；
11. `docs/CS599_大作业报告.md` 存在；
12. `.env.example` 和 `.gitignore` 正确；
13. 不硬编码 API Key；
14. README 中有参考与致谢。

------

# 十九、优先级

如果时间不够，请按下面顺序做：

## P0：必须完成

- Streamlit 页面；
- 规则 fallback；
- 目标点选择；
- 路径规划；
- 安全检查；
- 路线图；
- 报告生成；
- README；
- specs 三个文档。

## P1：尽量完成

- LangGraph 工作流；
- pytest 测试；
- 工具调用日志；
- docs 报告草稿；
- demo_script。

## P2：有时间再做

- 真实 VLM 接入；
- Docker；
- FastAPI；
- 历史任务数据库；
- 云服务器部署；
- LangSmith / LLMOps。

不要为了 P2 影响 P0。

------

# 二十、完成后请输出

修改完成后，请输出：

1. 新增/修改的文件列表；
2. 如何安装依赖；
3. 如何启动页面；
4. 如何运行测试；
5. 当前实现了哪些课程要求；
6. 还缺哪些内容需要人工补充，例如学号、姓名、PDF 导出、GitHub 添加 qxr777。