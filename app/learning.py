"""Hints and course feedback driven by observed execution results."""

TOPIC_HINTS = {
    "maximum": ("先跟踪第一次比较前的最大值。", "检查初始最大值是否来自输入。尝试全是负数的输入。"),
    "passing": ("单独跟踪刚好 60 分的学生。", "检查比较符是否把等于 60 的情况也包含进来。"),
    "summation": ("把 N 设为 1，逐次写出循环变量。", "检查循环的结束条件是否包含 N。"),
    "artemis-hello": ("把你输出的这一行和题目逐字符比较。", "重点看看最后一个字符。"),
}


def grade(cases):
    if not cases:
        return None
    total = sum(case.get("weight", 1) for case in cases)
    score = sum(case.get("weight", 1) for case in cases if case["state"] == "passed")
    return {"score": score, "total": total, "passed": all(c["state"] == "passed" for c in cases)}


def hints(course, cases, issues, authored=None):
    if not course or course == "free":
        return []
    failed = next((case for case in cases if case["state"] != "passed"), None)
    if failed and (failed["state"] == "wrong" or authored):
        direct = f"先复盘「{failed['label']}」这组用例，找出代码第一次与预期不一致的位置。"
        if authored:
            return [direct, *authored]
        more = TOPIC_HINTS.get(course, ("", "把用例的输入、预期输出和你的每一步结果放在一起核对。"))
        return [direct, *([more[0]] if more[0] else []), more[1]]
    first = next((issue for issue in issues if issue["level"] == "error"), None)
    if first:
        location = f"第 {first['line']} 行附近" if first.get("line") else "第一个报错的位置"
        return [f"先检查{location}，并对照上方的诊断。", first["detail"]]
    return []
