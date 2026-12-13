"""Isolate Friendly Traceback's process-wide source cache from the web server."""

import json
from pathlib import Path
import subprocess
import sys


CHINESE_HINTS = (
    ("forgot to add a colon", "补上语句结尾的冒号，并检查下面的代码是否比这一行多缩进一层。"),
    ("expected to begin a new indented block", "这一行应当开始一个缩进的代码块。检查它是否比上面的条件、循环或函数头多缩进一层。"),
    ("was never closed", "从标出的左括号开始找对应的右括号。括号里还有括号时，从里到外逐对检查。"),
    ("does not match the opening", "检查左右括号的类型和顺序，例如方括号和圆括号要各自配对。"),
    ("closing quote", "字符串需要成对的引号。检查末尾是否用了与开头相同的引号。"),
    ("inside a function or method", "把返回语句写在函数体内。如果只是想显示结果，可以直接输出。"),
    ("insert an operator", "两个值或表达式直接相邻时，检查中间是否漏了运算符或分隔符。"),
    ("three equal signs", "在 Python 中比较值是否相等使用两个等号 `==`。"),
    ("instead of an equality operator", "条件中要比较两个值时用 `==`。单个等号用来赋值。"),
    ("parentheses to call it", "函数调用需要圆括号，把要打印的内容写在 `print(...)` 的括号内。"),
)


def explain_syntax_error(source):
    """Return an optional explanation without exposing tracebacks from the worker."""
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        process = subprocess.run(
            [sys.executable, "-I", "-X", "utf8", str(Path(__file__).resolve())],
            input=source,
            capture_output=True,
            encoding="utf-8",
            creationflags=flags,
            timeout=4,
            check=True,
        )
        return json.loads(process.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _deny_execution(event, _arguments):
    if event == "exec":
        raise RuntimeError("Only syntax analysis is allowed")


def _analyze(source):
    from friendly_traceback.core import FriendlyTraceback
    from friendly_traceback.source_cache import cache

    # Some upstream traceback helpers re-execute snippets to recover positions.
    # Only compilation is permitted in this dedicated worker.
    sys.addaudithook(_deny_execution)
    filename = "<zhuhang-submission>"
    cache.add(filename, source)
    try:
        compile(source, filename, "exec")
    except SyntaxError as error:
        analysis = FriendlyTraceback(type(error), error, error.__traceback__)
        analysis.assign_cause()
        cause = analysis.info.get("cause", "").strip()
        if not cause or cause.startswith(("Currently, I cannot guess", "Internal error")):
            return None
        suggestion = analysis.info.get("suggest", "").strip()
        details = (cause + " " + suggestion).casefold()
        hint = next((text for phrase, text in CHINESE_HINTS if phrase in details), None)
        return {
            "source": "Friendly Traceback",
            "hint": hint,
            "explanation": (cause + ("\n\n" + suggestion if suggestion else ""))[:700],
        }
    finally:
        cache.remove(filename)
    return None


if __name__ == "__main__":
    print(json.dumps(_analyze(sys.stdin.read()), ensure_ascii=False))
