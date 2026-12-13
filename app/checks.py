"""Parse source without executing it and provide small, inspectable teaching fixes."""
import ast
import difflib
import re

from pyflakes.checker import Checker
from pyflakes.messages import UndefinedName, UndefinedLocal
from tree_sitter import Language, Parser
import tree_sitter_c
import tree_sitter_cpp
import tree_sitter_java
import tree_sitter_javascript

from .friendly_diagnostics import explain_syntax_error

GRAMMARS = {name: Language(module.language()) for name, module in {
    "c": tree_sitter_c, "cpp": tree_sitter_cpp, "java": tree_sitter_java,
    "javascript": tree_sitter_javascript}.items()}


def finding(key, topic, title, detail, line=None, column=1, candidate=None, level="error", evidence="静态检查"):
    return dict(key=key, topic=topic, title=title, detail=detail, line=line, column=column,
                candidate=candidate, level=level, evidence=evidence)


def at_line(code, n, replacement):
    lines = code.split("\n")
    lines[n - 1] = replacement
    return "\n".join(lines)


def python_checks(code):
    try:
        tree = ast.parse(code)
        compile(tree, "<作业>", "exec")
    except (SyntaxError, ValueError, RecursionError) as exc:
        row = getattr(exc, "lineno", None) or 1
        col = getattr(exc, "offset", None) or 1
        msg = getattr(exc, "msg", str(exc))
        title = "这段语句无法解析"
        detail = "检查标出的语句和上一行的标点、缩进。解析器给出的原始提示是 " + msg
        fix = None
        if "expected ':'" in msg:
            title = "代码块开头缺少冒号"
            detail = "条件、循环和函数定义结束时需要一个冒号，下一行缩进的代码才属于这个代码块。"
            line = code.split("\n")[row - 1]
            fix = at_line(code, row, line[:col - 1] + ":" + line[col - 1:])
        elif isinstance(exc, IndentationError):
            title, detail = "代码块缩进不一致", "检查这一行属于哪个代码块。同一层语句要使用相同的缩进，建议每层用四个空格。"
        issue = finding("syntax.python", "语法结构", title, detail, row, col, fix)
        if isinstance(exc, SyntaxError):
            friendly = explain_syntax_error(code)
            if friendly:
                issue["friendly"] = friendly
        return [issue]
    results = []
    declared = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    declared.update(n.arg for n in ast.walk(tree) if isinstance(n, ast.arg))
    for msg in Checker(tree).messages:
        if not isinstance(msg, (UndefinedName, UndefinedLocal)):
            continue
        name = str(msg.message_args[0])
        row = code.split("\n")[msg.lineno - 1]
        byte_col = getattr(msg, "col", 0)
        col = len(row.encode()[:byte_col].decode("utf-8", "ignore"))
        similar = difflib.get_close_matches(name, declared - {name}, n=1, cutoff=.76)
        fix = None
        detail = f"程序在这里读取 {name}，但在这条路径上还找不到它的值。请检查拼写和赋值顺序。"
        if similar and row[col:col + len(name)] == name:
            fix = at_line(code, msg.lineno, row[:col] + similar[0] + row[col + len(name):])
            detail += f" 代码中已经定义了拼写相近的 {similar[0]}。"
        results.append(finding("name.undefined", "变量与作用域", f"变量 {name} 尚未定义",
                               detail, msg.lineno, col + 1, fix))
    for n in ast.walk(tree):
        if isinstance(n, ast.Subscript) and isinstance(n.value, (ast.List, ast.Tuple)):
            index = n.slice
            if isinstance(index, ast.Constant) and type(index.value) is int:
                if index.value >= len(n.value.elts):
                    results.append(finding("index.literal", "索引边界", "下标超出了序列的长度",
                        f"这段序列只有 {len(n.value.elts)} 项，从 0 开始编号，无法读取下标 {index.value}。", n.lineno))
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Div, ast.FloorDiv, ast.Mod)):
            if isinstance(n.right, ast.Constant) and n.right.value == 0:
                results.append(finding("arith.zero", "运算边界", "这条运算的除数是 0",
                                       "执行到这里会触发除零错误。先确定除数的来源，再决定遇到 0 时如何处理。", n.lineno))
        if isinstance(n, ast.BoolOp) and isinstance(n.op, ast.Or) and len(n.values) == 2:
            left, right = n.values
            if (isinstance(left, ast.Compare) and len(left.ops) == 1 and isinstance(left.ops[0], ast.Eq)
                    and isinstance(right, ast.Constant) and right.value and isinstance(left.left, ast.Name)):
                results.append(finding("condition.truthy", "条件判断", "or 右侧的常量始终为真",
                                       "右侧的值会单独判断。若想匹配两个取值，需要分别写出两个比较条件。",
                                       n.lineno, level="warning"))
    return results[:8]


def native_checks(code, lang):
    raw = code.encode()
    tree = Parser(GRAMMARS[lang]).parse(raw)
    results = []
    stack = [tree.root_node]
    while stack and len(results) < 8:
        node = stack.pop()
        if node.is_missing or node.is_error:
            row, col = node.start_point
            column = len(raw.splitlines()[row][:col].decode("utf-8", "ignore")) + 1 if row < len(raw.splitlines()) else 1
            token = node.type if node.is_missing else None
            fix = None
            if token in {";", ")", "]", "}", ":", "("}:
                fix = (raw[:node.start_byte] + token.encode() + raw[node.start_byte:]).decode()
            if node.is_missing:
                title, detail = f"这里缺少 {token}", f"解析器在这个位置期待符号 {token}。检查上一段语句是否已经结束，括号是否成对。"
            else:
                title, detail = "这段语句无法解析", "从标出的位置向前检查括号、运算符和语句结束符。修好第一处后可以重新检测。"
            results.append(finding("syntax." + (token or "expression"), "语法结构", title, detail, row + 1, column, fix))
            continue
        if node.type == "binary_expression":
            left = node.child_by_field_name("left")
            op = node.child_by_field_name("operator")
            right = node.child_by_field_name("right")
            if (lang == "java" and op and op.text == b"==" and left and right
                    and "string_literal" in (left.type, right.type)):
                results.append(finding("string.identity", "字符串比较", "核对这里是否要比较文字内容",
                    "Java 的 == 判断两边是否指向同一个对象。若题目需要比较文字内容，可以调用字符串的 equals 方法。",
                    node.start_point.row + 1, level="hint"))
            if (lang == "javascript" and op and op.text == b"||" and right and right.type == "number"
                    and re.fullmatch(rb"[1-9][0-9]*", right.text)):
                results.append(finding("condition.truthy", "条件判断", "逻辑或右侧是一个非零常量",
                    "这个数字单独参与判断时为真。如果本意是判断两个取值，请把两边的比较条件都写完整。",
                    node.start_point.row + 1, level="warning"))
            inner = left.child_by_field_name("operator") if left and left.type == "binary_expression" else None
            if op and inner and op.text in (b"<", b">", b"<=", b">=") and inner.text in (b"<", b">", b"<=", b">="):
                mid = left.child_by_field_name("right")
                fix = None
                if mid and mid.type == "identifier":
                    fix = (raw[:op.start_byte] + b"&& " + mid.text + b" " + raw[op.start_byte:]).decode()
                results.append(finding("condition.chain", "区间判断", "区间需要写成两个比较",
                    "这里会先得到左侧比较的结果，再把它与右边比较。要同时检查上下界，可以用 && 连接两个条件。",
                    node.start_point.row + 1, candidate=fix, level="warning"))
        stack.extend(reversed(node.children))
    return results


def static_checks(code, lang):
    return python_checks(code) if lang == "python" else native_checks(code, lang)


def exercise_fix(code, lang, course, failed):
    """Offer a localized edit only after observing an actual failing course case."""
    if not failed:
        return None
    if course == "maximum":
        pattern = r"\b(best|largest|max_value|maximum|maxVal)\s*=\s*(?P<target>0)\b"
        if lang == "python":
            source = re.search(r"(?m)^\s*for\s+\w+\s+in\s+(\w+)\s*:", code)
        else:
            source = re.search(r"\b(\w+)\s*\[\s*\w+\s*\]\s*>\s*(?:best|largest|max_value|maximum|maxVal)\b", code)
        if not source:
            return None
        replacement = source[1] + "[0]"
        title, detail, topic = "初始最大值漏掉了全负数", "把 0 作为当前最大值时，负数都无法替换它。题目保证有三个输入，可以从第一个输入值开始比较。", "初始值选择"
    elif course == "passing":
        pattern, replacement = r"(?P<target>(?<![>=])>(?!=))\s*60\b", ">="
        title, detail, topic = "刚好 60 分也应该计入", "题目把 60 分算作及格。严格大于会漏掉这个边界，使用大于或等于可以把它包含进来。", "临界值判断"
    elif course == "summation":
        pattern = r"\brange\s*\(\s*1\s*,\s*(?P<target>n)\s*\)" if lang == "python" else r"\bi\s*(?P<target><)(?!=)\s*n\b"
        replacement = "n + 1" if lang == "python" else "<="
        title, detail, topic = "循环没有取到最后一个数", "题目要求把 N 也加进去。当前循环在取到 N 之前已经停止。", "循环边界"
    else:
        return None
    hits = [m for m in re.finditer(pattern, code) if not re.search(
        r"(?:#|//|/\*)", code[code.rfind("\n", 0, m.start()) + 1:m.start()])]
    if len(hits) != 1:
        return None
    a, b = hits[0].span("target")
    fix = code[:a] + replacement + code[b:]
    return finding("course." + course, topic, title, detail, code.count("\n", 0, a) + 1,
                   a - code.rfind("\n", 0, a), fix, evidence="样例与代码")

