"""Local Docker execution. No source code leaves the machine."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from . import judge0

ROOT = Path(__file__).resolve().parent.parent
IMAGE = os.getenv("CLASSROOM_IMAGE", "zhuhang-classroom:2")
EMBEDDED_RUNNER = os.getenv("CLASSROOM_EMBEDDED_RUNNER") == "1"
SLOTS = threading.BoundedSemaphore(2)
FLAGS = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def available():
    if judge0.URL:
        try:
            return len(judge0.languages()) == 5
        except (ValueError, KeyError, OSError):
            return False
    return local_available()


def local_available():
    if not shutil.which("docker"):
        return False
    try:
        proc = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", IMAGE],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4, **FLAGS)
        return proc.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


class SandboxUnavailable(RuntimeError):
    pass


def uses_judge0(language):
    return bool(judge0.URL and language in judge0.LABEL)


def execute(language, code, cases, *, assembly=False, optimization="O1", exact_input=False):
    if uses_judge0(language) and not (assembly or exact_input):
        try:
            return judge0.execute(language, code, cases)
        except (ValueError, KeyError, OSError) as exc:
            raise SandboxUnavailable("Judge0 无法完成运行，请检查所配置的课程执行服务。") from exc
    if not SLOTS.acquire(timeout=12):
        raise SandboxUnavailable("沙箱正在处理其他提交，请稍后重新检测。")
    name = "zhuhang-" + uuid.uuid4().hex
    # R checks for at least 256 open-file slots during startup.
    file_limit = "256:256" if language == "r" else "128:128"
    argv = ["docker", "run", "--rm", "--pull=never", "--name", name, "-i",
            "--network=none", "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
            "--pids-limit=72", "--memory=512m", "--memory-swap=512m", "--cpus=1",
            "--ulimit", f"nofile={file_limit}", "--user=65534:65534",
            "--tmpfs", "/work:rw,exec,nosuid,nodev,size=64m,mode=1777",
            "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777"]
    if not EMBEDDED_RUNNER:
        argv += ["--mount", f"type=bind,source={ROOT / 'sandbox' / 'worker.py'},target=/runner.py,readonly"]
    argv.append(IMAGE)
    payload = json.dumps({"language": language, "code": code, "cases": [{"stdin": c["stdin"]} for c in cases],
                          "assembly": assembly, "optimization": optimization, "exact_input": exact_input}).encode()
    proc = None
    try:
        with tempfile.TemporaryFile() as output:
            proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=output, stderr=subprocess.DEVNULL, **FLAGS)
            proc.stdin.write(payload)
            proc.stdin.close()
            start = time.monotonic()
            while proc.poll() is None:
                if os.fstat(output.fileno()).st_size > 160_000 or time.monotonic() - start > 26:
                    raise SandboxUnavailable("沙箱输出或等待时间达到上限。请缩短程序输出后重试。")
                time.sleep(.06)
            output.seek(0)
            data = output.read(160_001)
            if proc.returncode or len(data) > 160_000:
                raise SandboxUnavailable("执行环境未就绪。可从项目启动脚本重建沙箱后再试。")
            result = json.loads(data)
            if not isinstance(result.get("runs"), list) or not isinstance(result.get("compile"), dict):
                raise ValueError("invalid result")
            return result
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        raise SandboxUnavailable("沙箱没有返回可用结果。请确认 Docker 已启动，再重新检测。") from exc
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=3)
            try:
                subprocess.run(["docker", "rm", "-f", name], timeout=5,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **FLAGS)
            except (OSError, subprocess.TimeoutExpired):
                pass
        SLOTS.release()

