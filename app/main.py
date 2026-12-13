import os
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationInfo, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import artemis, codesleuth, compiler_explorer, judge0, judge0_ide, learning, sandbox, storage, tutor, upstream
from .checks import exercise_fix, finding, static_checks
from .courses import COURSES as CLASSROOM_COURSES, starter as classroom_starter
from .exercism import exercise_repair
from .language_examples import extended_repair, language_examples
from .languages import LANGUAGES, NATIVE_DIAGNOSTIC_LANGUAGES

COURSES = {**CLASSROOM_COURSES, **artemis.COURSES, **codesleuth.COURSES}


def course_languages(course):
    if course == "free":
        return LANGUAGES
    task = COURSES[course]
    return task.get("languages", [language for language in LANGUAGES if language in NATIVE_DIAGNOSTIC_LANGUAGES])


def starter(language, course):
    if course in artemis.COURSES:
        return artemis.SAMPLES[language]
    if course in codesleuth.COURSES:
        return codesleuth.starter(language, course)
    return classroom_starter(language, course)


@asynccontextmanager
async def lifespan(_):
    storage.initialize()
    yield


app = FastAPI(title="逐行 · 编程调试工作台", lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]", "testserver"])


@app.middleware("http")
async def local_api(request, call_next):
    if request.url.path.startswith("/api/"):
        if int(request.headers.get("content-length") or 0) > 180_000:
            return JSONResponse({"detail": "文件过大，请提交单个课程代码文件。"}, status_code=413)
        if request.method == "POST" and request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "请从本机工作台提交。"}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def profile(request, response):
    owner = request.cookies.get("zhuhang_student", "")
    if not re.fullmatch(r"[0-9a-f]{48}", owner):
        owner = secrets.token_hex(24)
        response.set_cookie("zhuhang_student", owner, httponly=True, samesite="strict", max_age=31536000)
    return owner


class SourceSubmission(BaseModel):
    language: str
    code: str = Field(min_length=1, max_length=24000)

    @field_validator("language")
    @classmethod
    def known_language(cls, language):
        if language not in LANGUAGES:
            raise ValueError("所选编程语言不可用")
        return language


class Submission(SourceSubmission):
    course: str = "free"

    @field_validator("course")
    @classmethod
    def known_course(cls, course, info: ValidationInfo):
        if course != "free" and course not in COURSES:
            raise ValueError("练习不存在")
        if info.data.get("language") not in course_languages(course):
            raise ValueError("这道练习没有提供所选语言")
        return course


class TutorQuestion(Submission):
    title: str = Field(max_length=240)
    detail: str = Field(max_length=2000)
    line: int | None = Field(default=None, ge=1, le=24000)
    known_fix: str | None = Field(default=None, max_length=1000)


class ConsoleSubmission(SourceSubmission):
    stdin: str = Field(default="", max_length=4096)


class AssemblySubmission(BaseModel):
    language: Literal["c", "cpp"]
    code: str = Field(min_length=1, max_length=24000)
    optimization: Literal["O0", "O1", "O2"] = "O1"


@app.get("/api/catalog")
def catalog(request: Request, response: Response):
    profile(request, response)
    ready = sandbox.available()
    return {"languages": LANGUAGES, "courses": {key: {**course, "languages": list(course_languages(key)), "samples": {
                lang: starter(lang, key) for lang in course_languages(key)}} for key, course in COURSES.items()},
            "model": tutor.model_name(), "sandbox": ready,
            "tools": {"available": sandbox.local_available() if judge0.URL else ready,
                      "console": judge0_ide.example(), "assembly": compiler_explorer.examples(),
                      "examples": language_examples()},
            "runnerName": "Judge0" if judge0.URL else "本机沙箱"}


@app.get("/api/health")
def health():
    return {"app": "zhuhang", "version": "0.3", "instance": os.getenv("CLASSROOM_DEPLOY_ID")}


@app.get("/api/upstreams")
def snapshots():
    return upstream.catalog()


@app.get("/api/upstreams/{project_id}/files")
def snapshot_files(project_id: str, path: str = Query("", max_length=700), offset: int = Query(0, ge=0)):
    try:
        return upstream.list_files(project_id, path, offset)
    except upstream.SnapshotError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


@app.get("/api/upstreams/{project_id}/file")
def snapshot_file(project_id: str, path: str = Query(..., max_length=700)):
    try:
        return upstream.read_file(project_id, path)
    except upstream.SnapshotError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


def build_cases(cases, runs):
    rows = []
    if len(runs) != len(cases):
        raise sandbox.SandboxUnavailable("沙箱未完成所有用例，请重试。")
    for case, run in zip(cases, runs):
        actual = run["stdout"].rstrip()
        if run["timeout"]:
            state = "timeout"
        elif run["truncated"]:
            state = "limit"
        elif run["code"]:
            state = "runtime"
        else:
            state = "passed" if actual.split() == case["expected"].split() else "wrong"
        rows.append({**case, "actual": actual[:2000], "ms": run["ms"], "state": state, "stderr": run["stderr"][-1500:]})
    return rows


def compiler_finding(info):
    msg = (info.get("stderr") or info.get("stdout") or "").strip()
    match = (re.search(r"\b[\w$]+\.\w+:(\d+)(?::(\d+))?", msg)
             or re.search(r"\b[\w$]+\.\w+\((\d+),\s*(\d+)\)", msg)
             or re.search(r"\b[\w$]+\.\w+(?: on)? line (\d+)", msg))
    row = int(match[1]) if match else None
    column = int(match[2]) if match and match.lastindex == 2 else 1
    detail = "请按标出的位置检查变量类型、声明和函数调用。"
    title = "编译器无法通过这段代码"
    if "cannot find symbol" in msg or "undeclared" in msg or "was not declared" in msg:
        title, detail = "这个名字没有对应的声明", "请检查变量或函数的拼写，并确认它在当前作用域内已经声明。"
    elif "incompatible types" in msg or "invalid conversion" in msg:
        title, detail = "两个值的类型不匹配", "检查赋值或函数参数两边需要的数据类型。编译器指出的位置可以帮助找到它们。"
    result = finding("compiler.error", "编译与类型", title, detail, row, column, evidence="编译器")
    result["raw"] = msg[:1800] or "编译超时或未返回诊断。"
    return result


def normalized_code(source):
    code = source.replace("\r\n", "\n").replace("\r", "\n")
    if not code.strip() or "\0" in code or len(code.encode()) > 65536:
        raise HTTPException(422, "请提交有效文本，最多 24,000 个字符和 64 KB。")
    return code


@app.post("/api/run")
def console_run(data: ConsoleSubmission):
    code = normalized_code(data.code)
    try:
        result = sandbox.execute(data.language, code, [{"stdin": data.stdin}], exact_input=True)
    except sandbox.SandboxUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    compilation = result["compile"]
    return {"compile": compilation, "run": result["runs"][0] if result["runs"] else None}


@app.post("/api/assembly")
def assembly_view(data: AssemblySubmission):
    code = normalized_code(data.code)
    try:
        result = sandbox.execute(data.language, code, [], assembly=True, optimization=data.optimization)
    except sandbox.SandboxUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    return compiler_explorer.result(result, code)


def verified_suggestion(code, language, course, cases, failed):
    suggestion = codesleuth.repair(code, language, course)
    if not suggestion and failed["state"] == "wrong":
        suggestion = (extended_repair(code, language, course) or exercise_fix(code, language, course, failed)
                      or exercise_repair(code, language, course)
                      or (artemis.repair(code) if course in artemis.COURSES else None))
    if not suggestion:
        return None
    fixed = sandbox.execute(language, suggestion["candidate"], cases)
    if fixed["compile"]["code"] or fixed["compile"]["timeout"]:
        return None
    retest = build_cases(cases, fixed["runs"])
    if not all(case["state"] == "passed" for case in retest):
        return None
    return {**suggestion, "verified": len(retest)}


def analyze(submission):
    lang, course = submission.language, submission.course
    code = normalized_code(submission.code)
    diagnostics = static_checks(code, lang) if lang in NATIVE_DIAGNOSTIC_LANGUAGES else []
    response = {"issues": diagnostics, "cases": [], "runner": "未运行", "note": None}
    cases = COURSES.get(course, {}).get("cases", [])
    if any(item["level"] == "error" and item["key"].startswith("syntax.") for item in diagnostics):
        response["note"] = "修正语法后，可以继续检查程序行为。"
        return response
    if not cases and (lang == "python" or sandbox.uses_judge0(lang)):
        response["note"] = "已完成静态检查，自由检测没有指定预期输出。"
        return response
    try:
        result = sandbox.execute(lang, code, cases)
        response["runner"] = "Judge0" if sandbox.uses_judge0(lang) else "本机沙箱"
        compilation = result["compile"]
        if compilation["timeout"] or compilation["code"]:
            diagnostics.append(compiler_finding(compilation))
            return response
        warnings = compilation["stderr"]
        if "warning:" in warnings:
            note = compiler_finding(compilation)
            note.update(key="compiler.warning", level="warning", title="编译器给出一条提醒",
                        detail="程序可以编译。请对照这条原始提示检查类型、格式符或变量使用。")
            diagnostics.append(note)
        rows = build_cases(cases, result["runs"])
        response["cases"] = rows
        failed = next((c for c in rows if c["state"] != "passed"), None)
        if not failed:
            if not cases:
                if not result.get("compile_checked", True):
                    response["note"] = "请在运行工具中执行程序，以查看该语言的运行诊断。"
                else:
                    response["note"] = "已完成代码检查，自由检测没有指定预期输出。"
            return response
        suggestion = verified_suggestion(code, lang, course, cases, failed)
        if suggestion:
            diagnostics.append(suggestion)
            return response
        if failed["state"] == "wrong":
            diagnostics.append(finding("course.output", "输出与题意", "输出与课程样例不一致",
                f"输入 {failed['stdin']} 时，预期为 {failed['expected']}，程序得到 {failed['actual'] or '空输出'}。"
                "请检查计算过程和输出格式。", evidence="运行样例"))
        else:
            label = {"runtime": "程序在运行时中断", "timeout": "运行超过时间限制", "limit": "输出超过长度限制"}[failed["state"]]
            trace = re.findall(r'(?:line |\.java:|\.js:)(\d+)', failed["stderr"])
            item = finding("run." + failed["state"], "运行异常", label,
                           f"触发问题的输入是 {failed['stdin']}。检查循环退出条件、索引和输入读取方式。",
                           int(trace[-1]) if trace else None, evidence="运行样例")
            item["raw"] = failed["stderr"]
            diagnostics.append(item)
    except sandbox.SandboxUnavailable as exc:
        response["note"] = str(exc)
        response["runner"] = "沙箱不可用"
    return response


@app.post("/api/analyze")
def submit(data: Submission, request: Request, response: Response):
    owner = profile(request, response)
    result = review(data)
    storage.save(owner, data.language, data.course, data.code, result["issues"], result["grade"])
    if data.course != "free":
        result["progress"] = storage.practice_progress(owner)
    return result


@app.get("/api/notebook")
def notebook(request: Request, response: Response):
    return {"entries": storage.all_entries(profile(request, response))}


@app.get("/api/progress")
def progress(request: Request, response: Response):
    return {"items": storage.practice_progress(profile(request, response))}


def review(data):
    result = analyze(data)
    result["grade"] = learning.grade(result["cases"])
    result["hints"] = learning.hints(data.course, result["cases"], result["issues"],
                                     COURSES.get(data.course, {}).get("hints"))
    return result


@app.get("/api/example/{course}/{language}")
def example(course: str, language: str):
    if course not in COURSES or language not in course_languages(course):
        raise HTTPException(404, "练习或语言不存在。")
    return review(Submission(course=course, language=language, code=starter(language, course)))


@app.post("/api/tutor")
def ask_tutor(question: TutorQuestion):
    try:
        info = {"title": question.title, "detail": question.detail, "line": question.line,
                "known_fix": question.known_fix}
        task = COURSES.get(question.course, {}).get("description", "自由代码检测")
        return tutor.explain(question.language, question.code, task, info)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except (ImportError, OSError, KeyError, ValueError, TypeError) as exc:
        raise HTTPException(503, "模型这次没有返回可读的讲解，请重试。已有的规则结论仍可查看。") from exc


DIST = Path(__file__).resolve().parent.parent / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")

