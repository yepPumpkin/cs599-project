# API Spec

当前交付使用 Streamlit，以下为企业集成的未来接口契约。

## POST /api/mission/plan
输入：`{ "user_input": string, "scene_image_path": string|null }`。返回任务结构、航点、路线、距离、安全检查、工具日志和报告。无目标时返回可解释 warning，不产生飞控指令。

## GET /api/mission/{id}
查询历史任务状态、输入、路线摘要及执行时间。不存在返回 404。

## GET /api/mission/{id}/report
以 Markdown 或 PDF 返回任务报告；未完成任务返回 409。
