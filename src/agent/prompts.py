MISSION_PARSE_PROMPT = """你是电力巡检任务规划助手。请将用户任务解析为 JSON，字段包括：
mission_type、targets、constraints、must_return_home、avoid_obstacles、
need_safety_check、need_report。只输出 JSON，不生成飞控指令。"""

TARGET_KEYWORDS = {
    "power_room": ("配电房", "电房", "power room"),
    "transformer": ("变压器", "transformer"),
    "solar_panel": ("光伏板", "光伏区域", "solar panel"),
    "parking_lot": ("停车场", "parking lot"),
}
