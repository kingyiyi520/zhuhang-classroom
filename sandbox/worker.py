"""Runs inside the disposable, offline toolchain container only."""
import json
import os
import re
import resource
import signal
import subprocess
import sys
import time
from functools import partial
from pathlib import Path

WORK = Path("/work")
FILENAMES = {"python": "main.py", "c": "main.c", "cpp": "main.cpp",
             "java": "Main.java", "javascript": "main.js",
             "typescript": "main.ts", "go": "main.go", "rust": "main.rs",
             "csharp": "Main.cs", "php": "main.php", "ruby": "main.rb",
             "lua": "main.lua", "bash": "main.sh", "perl": "main.pl",
             "sql": "main.sql", "r": "main.r", "kotlin": "Main.kt",
             "scala": "Main.scala", "fortran": "main.f90", "pascal": "main.pas",
             "haskell": "Main.hs", "tcl": "main.tcl", "awk": "main.awk"}
PROGRAM = "/work/program"
JVM = ["java", "-Xmx112m", "-XX:ActiveProcessorCount=1", "-XX:+UseSerialGC", "-XX:-UsePerfData"]


def file_limit(maximum):
    resource.setrlimit(resource.RLIMIT_FSIZE, (maximum,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def invoke(argv, stdin="", seconds=3, stdout_limit=8192, environment=None, file_bytes=4 * 1024 * 1024):
    start = time.monotonic()
    with open("/work/.stdout", "w+b") as out, open("/work/.stderr", "w+b") as err:
        proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=out, stderr=err,
                                cwd=WORK, start_new_session=True, preexec_fn=partial(file_limit, file_bytes),
                                env=environment)
        timed_out = False
        try:
            proc.communicate(stdin.encode("utf-8"), timeout=seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        out.seek(0)
        err.seek(0)
        stdout = out.read(stdout_limit + 1)
        stderr = err.read(4096).decode("utf-8", "replace")
    return {"code": proc.returncode, "stdout": stdout[:stdout_limit].decode("utf-8", "replace"),
            "stderr": stderr, "truncated": len(stdout) > stdout_limit, "timeout": timed_out,
            "ms": round((time.monotonic() - start) * 1000)}


def compile_assembly(language, source, optimization):
    toolchains = {"c": ("gcc", "c17", "example.c"), "cpp": ("g++", "c++17", "example.cpp")}
    if language not in toolchains or optimization not in {"O0", "O1", "O2"}:
        raise ValueError("unsupported assembly configuration")
    compiler, standard, filename = toolchains[language]
    (WORK / filename).write_text(source, encoding="utf-8")
    compiled = invoke(
        [compiler, f"-std={standard}", f"-{optimization}", "-S", "-g1", "-fdiagnostics-color=never",
         filename, "-o", "-"],
        seconds=10,
        stdout_limit=20_000,
    )
    assembly = compiled["stdout"]
    compiled["stdout"] = ""
    return {"compile": compiled, "runs": [], "assembly": assembly, "assembly_truncated": compiled["truncated"]}


def extra_toolchain(lang, name, with_runs):
    """Return shell-free commands to check and run a source file."""
    interpreted = {
        "php": (["php", "-n", "-l", name], ["php", "-n", name]),
        "ruby": (["ruby", "--disable-gems", "-c", name], ["ruby", "--disable-gems", name]),
        "lua": (["luac5.4", "-p", name], ["lua5.4", name]),
        "bash": (["bash", "--noprofile", "--norc", "-n", name], ["bash", "--noprofile", "--norc", name]),
        # perl -c executes BEGIN blocks, so there is no separate check step.
        "perl": (None, ["perl", name]),
        # The SQL script is supplied on stdin during the run.
        "sql": (None, ["sqlite3", "-safe", "-batch", "-bail", "-noheader", ":memory:"]),
        "r": (["Rscript", "--vanilla", "-e", f'invisible(parse(file="{name}"))'], ["Rscript", "--vanilla", name]),
        "awk": (["mawk", "-W", "dump", "-f", name], ["mawk", "-f", name]),
    }
    if lang in interpreted:
        return interpreted[lang]
    if lang == "tcl":
        # Tcl has no compile-only invocation. info complete checks bracket and quote balance
        # on input text without evaluating it as Tcl.
        script = WORK / ".syntax.tcl"
        script.write_text(
            'set stream [open [lindex $argv 0] r]\n'
            'set source [read $stream]\nclose $stream\n'
            'if {![info complete $source]} {puts stderr "Tcl: incomplete command"; exit 1}\n',
            encoding="utf-8",
        )
        return ["tclsh", str(script), name], ["tclsh", name]
    if lang == "typescript":
        return (["tsc", "--target", "ES2020", "--module", "commonjs", "--pretty", "false",
                 "--skipLibCheck", "--typeRoots", "/usr/share/nodejs/@types", "--types", "node",
                 "--outDir", "/work/.typescript", "--noEmitOnError", name],
                ["node", "--max-old-space-size=64", "/work/.typescript/main.js"])
    if lang == "go":
        return ["go", "build", "-p", "1", "-ldflags=-s -w", "-o", PROGRAM, name], [PROGRAM]
    if lang == "rust":
        return ["rustc", "--edition=2021", "--color=never", "-C", "strip=symbols", "-o", PROGRAM, name], [PROGRAM]
    if lang == "csharp":
        return ["mcs", "-out:/work/program.exe", name], ["mono", "/work/program.exe"]
    if lang == "fortran":
        output = ["-o", PROGRAM] if with_runs else ["-fsyntax-only"]
        return ["gfortran", "-fdiagnostics-color=never", *output, name], [PROGRAM]
    if lang == "pascal":
        return ["fpc", "-v0", "-FE/work", "-FU/work", f"-o{PROGRAM}", name], [PROGRAM]
    if lang == "haskell":
        output = ["-o", PROGRAM] if with_runs else ["-fno-code"]
        return ["ghc", "-O0", "-v0", "-outputdir", "/work/.ghc", *output, name], [PROGRAM]
    if lang == "kotlin":
        return (["kotlinc", "-J-Xmx192m", "-J-XX:ActiveProcessorCount=1", name, "-d", "/work/.kotlin"],
                [*JVM, "-cp", "/work/.kotlin:/usr/share/java/kotlin-stdlib.jar", "MainKt"])
    if lang == "scala":
        return (["scalac", "-J-Xmx192m", "-J-XX:ActiveProcessorCount=1", "-target:jvm-1.8", name],
                [*JVM, "-cp", "/work:/usr/share/java/scala-library.jar", "Main"])
    raise ValueError("unsupported language")


def toolchain_environment(lang):
    environment = {**os.environ, "HOME": str(WORK)}
    if lang == "go":
        environment.update(GO111MODULE="off", GOPROXY="off", GOSUMDB="off", CGO_ENABLED="0",
                           GOMAXPROCS="1", GOCACHE=str(WORK / ".go-cache"))
    return environment


def run(payload):
    lang, source = payload["language"], payload["code"]
    if payload.get("assembly"):
        return compile_assembly(lang, source, payload.get("optimization", "O1"))
    name = FILENAMES[lang]
    if lang == "java":
        # Java permits the entry class to have a different name from Main.
        declarations = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"', ' ', source, flags=re.S)
        match = re.search(r"\bpublic\s+(?:(?:final|abstract)\s+)*class\s+([A-Za-z_$][\w$]*)", declarations)
        if not match:
            match = re.search(r"\bclass\s+([A-Za-z_$][\w$]*)", declarations)
        classname = match.group(1) if match else "Main"
        name = classname + ".java"
        package = re.search(r"(?m)^\s*package\s+([\w.]+)\s*;", declarations)
        if package:
            classname = package[1] + "." + classname
    (WORK / name).write_text(source, encoding="utf-8")
    compile_cmd = None
    if lang in {"c", "cpp"}:
        cc = "gcc" if lang == "c" else "g++"
        standard = "-std=c17" if lang == "c" else "-std=c++17"
        compile_cmd = [cc, standard, "-Wall", "-Wextra", "-Wformat=2", "-fdiagnostics-color=never",
                       "-O1", name, "-o", "/work/program"] if payload["cases"] else [
                       cc, standard, "-Wall", "-Wextra", "-Wformat=2", "-fdiagnostics-color=never",
                       "-fsyntax-only", name]
        cmd = ["/work/program"]
    elif lang == "java":
        compile_cmd = ["javac", "-J-Xmx128m", "-J-XX:ActiveProcessorCount=1", "-proc:none",
                       "-encoding", "UTF-8", "-Xlint:all", "-d", "/work", name]
        cmd = ["java", "-Xmx96m", "-XX:ActiveProcessorCount=1", "-XX:+UseSerialGC",
               "-XX:-UsePerfData", "-cp", "/work", classname]
    elif lang == "javascript":
        compile_cmd = ["node", "--check", name]
        cmd = ["node", "--max-old-space-size=64", name]
    elif lang == "python":
        compile_cmd = ["python3", "-I", "-m", "py_compile", name]
        cmd = ["python3", "-I", name]
    else:
        compile_cmd, cmd = extra_toolchain(lang, name, bool(payload["cases"]))
    environment = toolchain_environment(lang)
    if compile_cmd:
        compile_seconds = 18 if lang in {"go", "kotlin", "scala", "haskell"} else 10
        file_bytes = (32 if lang in {"go", "rust", "haskell"} else 4) * 1024 * 1024
        compilation = invoke(compile_cmd, seconds=compile_seconds, environment=environment, file_bytes=file_bytes)
        if compilation["code"] and not compilation["stderr"]:
            compilation["stderr"] = compilation["stdout"][:4096]
    else:
        compilation = {"code": 0, "stdout": "", "stderr": "", "truncated": False, "timeout": False, "ms": 0}
    if compilation["code"] or compilation["timeout"]:
        return {"compile": compilation, "compile_checked": True, "runs": []}
    suffix = "" if payload.get("exact_input") else "\n"
    runs = [invoke(cmd, source if lang == "sql" else case["stdin"] + suffix, environment=environment)
            for case in payload["cases"]]
    return {"compile": compilation, "compile_checked": compile_cmd is not None, "runs": runs}


if __name__ == "__main__":
    print(json.dumps(run(json.load(sys.stdin)), ensure_ascii=True))

