"""Artemis's GCC Hello World exercise, adapted to the single-file runner."""
REVISION = "effa2b18f706c8ade51e02d9eff361955dc047db"
SOURCE = (f"https://github.com/ls1intum/Artemis/tree/{REVISION}"
          "/src/main/resources/templates/c/gcc")
COURSES = {
    "artemis-hello": {
        "title": "Hello World 输出检查",
        "topic": "输出格式",
        "description": "输出一行 Hello world!。留意末尾的标点符号。",
        "source": {"name": "Artemis", "url": SOURCE, "license": "MIT"},
        "cases": [{"label": "核对标准输出", "stdin": "", "expected": "Hello world!", "weight": 1}],
    },
}
SAMPLES = {
    "python": 'print("Hello world")\n',
    "c": '#include <stdio.h>\n\nint main(void) {\n    printf("Hello world\\n");\n    return 0;\n}\n',
    "cpp": '#include <iostream>\n\nint main() {\n    std::cout << "Hello world\\n";\n    return 0;\n}\n',
    "java": ('public class Main {\n    public static void main(String[] args) {\n'
             '        System.out.println("Hello world");\n    }\n}\n'),
    "javascript": 'console.log("Hello world");\n',
}


def repair(code):
    """Suggest the punctuation edit only when the exact beginner mistake is present."""
    from .checks import finding
    if code.count('"Hello world') != 1:
        return None
    offset = code.index('"Hello world') + len('"Hello world')
    if code[offset:offset + 1] not in ('"', '\\'):
        return None
    return finding("artemis.output.punctuation", "输出格式", "输出少了末尾的感叹号",
                   "预期输出的 world 后面有一个感叹号。请按题目原样输出。",
                   code.count("\n", 0, offset) + 1, offset - code.rfind("\n", 0, offset),
                   code[:offset] + "!" + code[offset:], evidence="样例与代码")
