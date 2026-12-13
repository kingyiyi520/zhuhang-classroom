"""Course data shared by the editor, sandbox, and repair verifier."""

from .exercism import EXERCISM_COURSES, PYTHON_EXERCISES, native_exercise_body
from .language_examples import EXTENDED_COURSE_LANGUAGES, extended_starter
from .languages import LANGUAGES, NATIVE_DIAGNOSTIC_LANGUAGES


def course_case(label, stdin, expected):
    return {"label": label, "stdin": stdin, "expected": expected}


COURSES = {
    "maximum": {
        "title": "三个数的最大值", "topic": "初始值选择",
        "description": "输入三个整数，输出其中最大的一个。三个数都可能是负数。",
        "cases": [course_case("普通输入", "4 9 2", "9"),
                  course_case("全是负数", "-5 -2 -9", "-2"),
                  course_case("相等的数", "7 7 3", "7")],
    },
    "passing": {
        "title": "统计及格人数", "topic": "临界值判断",
        "description": "输入三位同学的整数成绩，统计有多少人成绩达到 60 分。刚好 60 分也算及格。",
        "cases": [course_case("普通输入", "83 45 92", "2"),
                  course_case("刚好及格", "59 60 61", "2"),
                  course_case("全部压线", "60 60 60", "3")],
    },
    "summation": {
        "title": "从 1 加到 N", "topic": "循环边界",
        "description": "输入 0 到 100 之间的整数 N，计算 1 到 N 的整数之和，包含 N。输入 0 时输出 0。",
        "cases": [course_case("普通输入", "5", "15"),
                  course_case("单个数字", "1", "1"),
                  course_case("空区间", "0", "0")],
    },
}
for task in COURSES.values():
    task["languages"] = (*NATIVE_DIAGNOSTIC_LANGUAGES, *EXTENDED_COURSE_LANGUAGES)
COURSES.update({key: {**task, "languages": NATIVE_DIAGNOSTIC_LANGUAGES}
                for key, task in EXERCISM_COURSES.items()})


PYTHON_SAMPLES = {
    "maximum": """\
values = list(map(int, input().split()))
best = 0

for value in values:
    if value > best:
        best = value

print(best)
""",
    "passing": """\
scores = list(map(int, input().split()))
count = 0

for score in scores:
    if score > 60:
        count += 1

print(count)
""",
    "summation": """\
n = int(input())
total = 0

for i in range(1, n):
    total += i

print(total)
""",
}

READ = {
    "c": (
        "int values[3];\nfor (int i = 0; i < 3; i++) {\n    scanf(\"%d\", &values[i]);\n}",
        "int n;\nscanf(\"%d\", &n);",
    ),
    "cpp": (
        "int values[3];\nfor (int i = 0; i < 3; i++) {\n    std::cin >> values[i];\n}",
        "int n;\nstd::cin >> n;",
    ),
    "java": (
        "Scanner in = new Scanner(System.in);\nint[] values = {in.nextInt(), in.nextInt(), in.nextInt()};",
        "Scanner in = new Scanner(System.in);\nint n = in.nextInt();",
    ),
    "javascript": (
        "const values = require('fs').readFileSync(0, 'utf8').trim().split(/\\s+/).map(Number);",
        "const n = Number(require('fs').readFileSync(0, 'utf8').trim());",
    ),
}


def indent_block(block, width):
    return "\n".join(" " * width + line if line else "" for line in block.splitlines())


def starter(language, course):
    if course == "free":
        return ""
    if language in EXTENDED_COURSE_LANGUAGES:
        return extended_starter(language, course)
    if language == "python":
        if course in EXERCISM_COURSES:
            return PYTHON_EXERCISES[course]
        return PYTHON_SAMPLES[course]
    decl = "let" if language == "javascript" else "int"
    multiple, single = READ[language]
    if course in EXERCISM_COURSES:
        return wrap_starter(language, native_exercise_body(language, course, single))
    if course == "maximum":
        body = f"""{multiple}
{decl} best = 0;

for ({decl} i = 0; i < 3; i++) {{
    if (values[i] > best) {{
        best = values[i];
    }}
}}"""
        result = "best"
    elif course == "passing":
        body = f"""{multiple}
{decl} count = 0;

for ({decl} i = 0; i < 3; i++) {{
    if (values[i] > 60) {{
        count++;
    }}
}}"""
        result = "count"
    else:
        body = f"""{single}
{decl} total = 0;

for ({decl} i = 1; i < n; i++) {{
    total += i;
}}"""
        result = "total"
    output = {"c": f'printf("%d\\n", {result});',
              "cpp": f"std::cout << {result} << '\\n';",
              "java": f"System.out.println({result});",
              "javascript": f"console.log({result});"}[language]
    return wrap_starter(language, body + "\n\n" + output)


def wrap_starter(language, body):
    if language == "javascript":
        return body + "\n"
    if language == "java":
        return ("import java.util.Scanner;\n\npublic class Main {\n"
                "    public static void main(String[] args) {\n" + indent_block(body, 8) + "\n    }\n}\n")
    header = "#include <stdio.h>" if language == "c" else "#include <iostream>"
    entry = "int main(void)" if language == "c" else "int main()"
    return header + "\n\n" + entry + " {\n" + indent_block(body + "\nreturn 0;", 4) + "\n}\n"

