"""Prepare and launch a local classroom from source or the portable Windows package."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from urllib.request import ProxyHandler, build_opener
import venv
import webbrowser


ROOT = Path(__file__).resolve().parent
IMAGE = "zhuhang-classroom:3"
WINDOWS = os.name == "nt"
VENV = ROOT / ".venv"
PORTABLE = ROOT / "runtime" / "python" / "python.exe"


def check_command(*argv):
    return subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          text=True, encoding="utf-8", errors="replace", timeout=12)


def prepare_docker():
    if not shutil.which("docker"):
        raise RuntimeError("请先安装 Docker Desktop 或 Docker Engine，然后重新启动逐行。")
    engine = check_command("docker", "info", "--format", "{{.OSType}}")
    if engine.returncode and WINDOWS:
        print("正在启动 Docker Desktop…", flush=True)
        subprocess.run(["docker", "desktop", "start", "--detach"], check=False, timeout=30)
        for _ in range(45):
            time.sleep(2)
            engine = check_command("docker", "info", "--format", "{{.OSType}}")
            if not engine.returncode:
                break
    if engine.returncode or engine.stdout.strip() != "linux":
        raise RuntimeError("请启动 Docker 并切换到 Linux 容器模式后重试。")
    if check_command("docker", "image", "inspect", IMAGE).returncode:
        print("正在构建 23 种语言的执行环境，首次启动需要联网，请保持窗口开启。", flush=True)
        subprocess.run(["docker", "build", "-t", IMAGE, "-f", "sandbox/Dockerfile", "sandbox"],
                       cwd=ROOT, check=True)


def prepare_python():
    if WINDOWS and PORTABLE.is_file():
        return PORTABLE
    executable = VENV / ("Scripts/python.exe" if WINDOWS else "bin/python")
    if not executable.is_file():
        print("正在创建项目 Python 环境…", flush=True)
        venv.EnvBuilder(with_pip=True).create(VENV)
    requirements = ROOT / "requirements.txt"
    stamp = VENV / ".requirements-sha256"
    digest = hashlib.sha256(requirements.read_bytes()).hexdigest()
    if not stamp.is_file() or stamp.read_text(encoding="ascii") != digest:
        subprocess.run([str(executable), "-m", "pip", "install", "-r", str(requirements)],
                       cwd=ROOT, check=True)
        stamp.write_text(digest, encoding="ascii")
    return executable


def prepare_web():
    if (ROOT / "dist" / "index.html").is_file():
        return
    npm = shutil.which("npm.cmd" if WINDOWS else "npm")
    if not npm:
        raise RuntimeError("源码版需要 Node.js 22 或更新版本。Windows 也可以使用 GitHub Release 的预构建 ZIP。")
    print("正在构建网页…", flush=True)
    subprocess.run([npm, "ci"], cwd=ROOT, check=True)
    subprocess.run([npm, "run", "build"], cwd=ROOT, check=True)


def find_port(start, instance, open_browser):
    opener = build_opener(ProxyHandler({}))
    for port in range(start, min(start + 30, 65536)):
        with socket.socket() as listener:
            try:
                listener.bind(("127.0.0.1", port))
            except OSError:
                pass
            else:
                return port
        url = f"http://127.0.0.1:{port}/"
        try:
            with opener.open(url + "api/health", timeout=1) as response:
                if json.load(response).get("instance") != instance:
                    continue
        except (OSError, ValueError):
            continue
        print("工作台已启动，打开 " + url, flush=True)
        if open_browser:
            webbrowser.open(url)
        return None
    raise RuntimeError("没有可用的本地端口，请关闭占用程序或使用 --port 指定端口。")


def main():
    parser = argparse.ArgumentParser(description="部署并打开逐行编程工作台")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-open", action="store_true", help="启动服务时保持浏览器关闭")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("端口范围为 1024–65535")
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError("源码部署请使用 Python 3.12。")
    instance = hashlib.sha256(os.fsencode(os.path.normcase(ROOT))).hexdigest()[:16]
    port = find_port(args.port, instance, not args.no_open)
    if port is None:
        return 0
    prepare_docker()
    executable = prepare_python()
    prepare_web()
    env = dict(os.environ, CLASSROOM_IMAGE=IMAGE, CLASSROOM_EMBEDDED_RUNNER="1",
               CLASSROOM_DEPLOY_ID=instance)
    command = [str(executable), "-s", "-X", "utf8", "run.py", "--port", str(port)]
    if not args.no_open:
        command.append("--open")
    print(f"逐行工作台 http://127.0.0.1:{port}/", flush=True)
    return subprocess.call(command, cwd=ROOT, env=env)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(f"部署未完成。{exc}", file=sys.stderr)
        raise SystemExit(1)
    except KeyboardInterrupt:
        raise SystemExit(0)
