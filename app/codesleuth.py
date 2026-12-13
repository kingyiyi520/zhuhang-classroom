"""Offline CodeSleuth seed cases with output checks for the classroom runner."""

import re
from pathlib import Path


REVISION = "1c7cb3e0a62d372d9a2c7c51e1d87b198ec4f71d"
REPOSITORY = "https://github.com/yashrajagawane/codesleuth"
SEEDS = Path(__file__).with_name("vendor") / "codesleuth"


def _course(upstream_id, language, title, topic, description, expected, hints):
    return {
        "title": title, "topic": topic, "description": description, "languages": [language], "hints": hints,
        "cases": [{"label": "原始调试案例", "stdin": "", "expected": expected, "upstream_id": upstream_id}],
        "source": {
            "name": "CodeSleuth", "label": "CodeSleuth 调试案例", "license": "MIT", "revision": REVISION,
            "url": f"{REPOSITORY}/blob/{REVISION}/src/lib/seed.ts", "upstream_id": upstream_id,
        },
    }


COURSES = {
    "codesleuth-001": _course(
        "case-001", "javascript", "交易合计为什么崩溃", "数组边界",
        "运行内置的三笔交易，修正循环，使程序输出 Total: 40。",
        "Total: 40",
        ["检查程序在哪一次循环读取了不存在的交易。", "长度为 3 的数组只有下标 0、1、2。"],
    ),
    "codesleuth-005": _course(
        "case-005", "python", "互相串改的默认列表", "可变默认参数",
        "运行示例，修复默认列表的复用问题，让三个记录各自只含本人的初始检查。",
        "\n".join([
            "{'name': 'Alice', 'diagnoses': ['Alice_initial_check']}",
            "{'name': 'Bob', 'diagnoses': ['Bob_initial_check']}",
            "{'name': 'Charlie', 'diagnoses': ['Charlie_initial_check']}",
        ]),
        ["观察三条记录中的列表是否随着后续调用变化。", "想想函数的默认列表在哪个时点创建。"],
    ),
    "codesleuth-008": _course(
        "case-008", "java", "轨道计算中的整数溢出", "整数范围",
        "按程序给定的常数和公式计算周期，避免乘法溢出。使用内置输入时输出 ISS Period (seconds): 5544。",
        "ISS Period (seconds): 5544",
        ["检查最先溢出的是计算结果还是存放结果的变量。", "乘法开始前就要有一个 long 类型操作数。"],
    ),
}
COURSES["codesleuth-008"]["filenames"] = {"java": "OrbitalCalculator.java"}

SOURCES = {
    "codesleuth-001": (SEEDS / "case-001.js").read_text(encoding="utf-8"),
    "codesleuth-005": (SEEDS / "case-005.py").read_text(encoding="utf-8"),
    "codesleuth-008": (SEEDS / "case-008.java").read_text(encoding="utf-8"),
}

RULES = {
    "codesleuth-001": (
        re.compile(r"\bi\s*(?P<target><=)\s*transactions\.length\b"), "<",
        "最后一次循环访问了不存在的交易",
        "数组下标从 0 开始，最后一个位置比数组长度少 1。把循环条件改成严格小于数组长度即可。",
    ),
    "codesleuth-005": (
        re.compile(r"(?m)^(?P<indent>[ \t]*)def create_patient_record\(name,[ \t]*diagnoses[ \t]*=[ \t]*\[\]\):"),
        None, "多次调用共享了同一个默认列表",
        "函数定义时只创建一次默认列表。用 None 表示没有传入列表，并在每次调用时创建新列表。",
    ),
    "codesleuth-008": (
        re.compile(r"\b(?P<target>int aCubed\s*=\s*semiMajorAxisKm)\s*\*\s*semiMajorAxisKm\s*\*\s*semiMajorAxisKm"),
        "long aCubed = (long) semiMajorAxisKm", "立方运算超出 int 的范围",
        "只把结果存到 long 中来不及避免溢出。先把第一个操作数转换成 long，再进行乘法并保存长整型结果。",
    ),
}


def starter(language, course):
    if language not in COURSES[course]["languages"]:
        raise ValueError("Language does not match the CodeSleuth seed")
    return SOURCES[course]


def repair(code, language, course):
    """Suggest an edit for a recognized seed bug. The caller verifies the output."""
    if course not in RULES or language not in COURSES[course]["languages"]:
        return None
    pattern, replacement, title, detail = RULES[course]
    match = pattern.search(code)
    if not match:
        return None
    if course == "codesleuth-005":
        indent = match["indent"]
        start, end = match.span()
        replacement = (
            f"{indent}def create_patient_record(name, diagnoses=None):\n"
            f"{indent}    if diagnoses is None:\n"
            f"{indent}        diagnoses = []"
        )
    else:
        start, end = match.span("target")
    return {
        "key": f"codesleuth.{course}", "topic": COURSES[course]["topic"],
        "title": title, "detail": detail, "line": code.count("\n", 0, start) + 1,
        "column": start - code.rfind("\n", 0, start),
        "candidate": code[:start] + replacement + code[end:], "level": "error",
        "evidence": "CodeSleuth 调试用例",
    }
