"""Offline adapters for the canonical tests in Exercism's problem specifications."""

import json
import re
from pathlib import Path


REVISION = "81954f93026566a011560c8ae3a9a58f18c6b0fd"
DATA = Path(__file__).with_name("exercism_data")
SPECIFICATION = "https://github.com/exercism/problem-specifications"


def course_data(slug, *, title, topic, description, input_key, labels, property_name=None):
    data = json.loads((DATA / f"{slug}.json").read_text(encoding="utf-8"))
    upstream_cases = data["cases"]
    if property_name:
        upstream_cases = [
            case for section in upstream_cases for case in section["cases"]
            if case["property"] == property_name
        ]
    cases = []
    for case in upstream_cases:
        value = case["input"][input_key]
        if value not in labels:
            continue
        expected = case["expected"]
        if isinstance(expected, bool):
            expected = int(expected)
        cases.append({
            "label": labels[value], "stdin": str(value), "expected": str(expected),
            "upstream_id": case["uuid"], "upstream_description": case["description"],
        })
    return {
        "title": title, "topic": topic, "description": description, "cases": cases,
        "source": {
            "name": "Exercism", "label": "Exercism 标准测试", "license": "MIT",
            "revision": REVISION,
            "url": f"{SPECIFICATION}/blob/{REVISION}/exercises/{slug}/canonical-data.json",
            "selected_cases": len(cases), "available_cases": len(upstream_cases),
        },
    }


EXERCISM_COURSES = {
    "leap": course_data(
        "leap", title="判断闰年", topic="条件组合",
        description="输入一个公历年份。若可被 400 整除，或可被 4 整除但不可被 100 整除，输出 1，否则输出 0。",
        input_key="year",
        labels={2015: "普通平年", 1970: "偶数平年", 1996: "普通闰年", 1960: "末位为零的闰年",
                2100: "未来世纪平年", 1900: "世纪平年", 2000: "世纪闰年", 2400: "未来世纪闰年"},
    ),
    "raindrops": course_data(
        "raindrops", title="雨滴声", topic="独立分支",
        description="输入一个正整数。能被 3、5、7 整除时，分别按顺序拼接 Pling、Plang、Plong。都不能整除时输出原数。",
        input_key="number",
        labels={1: "最小正整数", 3: "三的倍数", 5: "五的倍数", 7: "七的倍数", 8: "无匹配因数",
                15: "同时匹配三和五", 35: "同时匹配五和七", 105: "三个条件都匹配"},
    ),
    "difference-of-squares": course_data(
        "difference-of-squares", title="平方差", topic="循环边界",
        description="输入 1 到 100 的整数 N，输出 1 到 N（含 N）的整数和的平方，减去这些整数平方的总和。",
        input_key="number", property_name="differenceOfSquares",
        labels={1: "只有一个数", 5: "普通范围", 100: "最大范围"},
    ),
}


PYTHON_EXERCISES = {
    "leap": """\
n = int(input())
leap = n % 4 == 0
print(int(leap))
""",
    "raindrops": """\
n = int(input())
sound = ""

if n % 3 == 0:
    sound += "Pling"
elif n % 5 == 0:
    sound += "Plang"
elif n % 7 == 0:
    sound += "Plong"

print(sound or n)
""",
    "difference-of-squares": """\
n = int(input())
total = 0
squares = 0

for i in range(1, n):
    total += i
    squares += i * i

print(total * total - squares)
""",
}


def native_exercise_body(language, course, read_single):
    decl = "let" if language == "javascript" else "int"
    print_line = {
        "c": 'printf("%d\\n", {expression});',
        "cpp": "std::cout << ({expression}) << '\\n';",
        "java": "System.out.println({expression});",
        "javascript": "console.log({expression});",
    }[language]
    if course == "leap":
        leap_type = {"c": "int", "cpp": "bool", "java": "boolean", "javascript": "const"}[language]
        output = print_line.format(expression="leap ? 1 : 0")
        return f"{read_single}\n{leap_type} leap = n % 4 == 0;\n{output}"

    if course == "difference-of-squares":
        output = print_line.format(expression="total * total - squares")
        return f"""{read_single}
{decl} total = 0;
{decl} squares = 0;

for ({decl} i = 1; i < n; i++) {{
    total += i;
    squares += i * i;
}}

{output}"""

    print_sound, print_number, end_line = {
        "c": ('printf("%s", "{sound}");', 'printf("%d", n);', "putchar('\\n');"),
        "cpp": ('std::cout << "{sound}";', "std::cout << n;", "std::cout << '\\n';"),
        "java": ('System.out.print("{sound}");', "System.out.print(n);", "System.out.println();"),
        "javascript": ('process.stdout.write("{sound}");', "process.stdout.write(String(n));",
                       "process.stdout.write('\\n');"),
    }[language]
    blocks = []
    for divisor, sound in ((3, "Pling"), (5, "Plang"), (7, "Plong")):
        output = print_sound.format(sound=sound)
        blocks.append(f"if (n % {divisor} == 0) {{\n    {output}\n    has_sound = 1;\n}}")
    conditions = " else ".join(blocks)
    return f"""{read_single}
{decl} has_sound = 0;

{conditions}
if (has_sound == 0) {{
    {print_number}
}}
{end_line}"""


def _repair_for_leap(code, language):
    pattern = r"(?m)^[ \t]*(?:\w+[ \t]+)?leap[ \t]*=[ \t]*(?P<test>n % 4 == 0);?[ \t]*$"
    match = re.search(pattern, code)
    if not match:
        return []
    op_or, op_and = ("or", "and") if language == "python" else ("||", "&&")
    start, end = match.span("test")
    return [(start, end, f"n % 400 == 0 {op_or} (n % 4 == 0 {op_and} n % 100 != 0)")]


def _repair_for_raindrops(code, language):
    if language == "python":
        pattern = r"(?m)^([ \t]*)(?P<branch>elif)(?= n % [57] == 0:)"
        return [(m.start("branch"), m.end("branch"), "if") for m in re.finditer(pattern, code)]
    pattern = r"(?m)^([ \t]*)\}(?P<join> else )(?=if \(n % [57] == 0\))"
    return [(m.start("join"), m.end("join"), "\n" + m[1]) for m in re.finditer(pattern, code)]


def _repair_for_difference(code, language):
    if language == "python":
        pattern, replacement = r"(?m)^\s*for i in range\(1, (?P<test>n)\):", "n + 1"
    else:
        pattern, replacement = r"for \((?:int|let) i = 1; i (?P<test><) n; i\+\+\)", "<="
    match = re.search(pattern, code)
    if not match:
        return []
    start, end = match.span("test")
    return [(start, end, replacement)]


REPAIRS = {
    "leap": (
        _repair_for_leap, "世纪年份还需要检查 400",
        "只检查能否被 4 整除会把 1900 等年份算作闰年。能被 100 整除的世纪年份还要能被 400 整除。",
    ),
    "raindrops": (
        _repair_for_raindrops, "条件需要分别判断",
        "一个数可能同时满足多个整除条件。把几个分支改为独立的 if，才能依次拼接所有匹配的声音。",
    ),
    "difference-of-squares": (
        _repair_for_difference, "循环漏掉了 N",
        "题目要求把 N 也纳入整数和与平方和。把循环上界调整为包含 N。",
    ),
}


def exercise_repair(code, language, course):
    """Return a suggested edit and issue fields for a caller to verify against course cases."""
    if course not in REPAIRS:
        return None
    repair, title, detail = REPAIRS[course]
    edits = repair(code, language)
    if not edits:
        return None
    offset = edits[0][0]
    candidate = code
    for start, end, replacement in reversed(edits):
        candidate = candidate[:start] + replacement + candidate[end:]
    return {
        "key": f"exercism.{course}", "topic": EXERCISM_COURSES[course]["topic"],
        "title": title, "detail": detail, "line": code.count("\n", 0, offset) + 1,
        "column": offset - code.rfind("\n", 0, offset),
        "candidate": candidate, "level": "error", "evidence": "Exercism 标准用例",
    }
