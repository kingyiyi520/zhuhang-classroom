"""The runnable default exercise shipped by Judge0 IDE (MIT)."""

from pathlib import Path

ROOT = Path(__file__).with_name("vendor") / "judge0_ide"
UPSTREAM = "https://github.com/judge0/ide/blob/4e0e7a4bfe3217e07f4a88967bc7d4837b8e38c0/js/ide.js"


def example():
    return {
        "language": "cpp",
        "code": (ROOT / "dijkstra.cpp").read_text(encoding="utf-8"),
        "stdin": (ROOT / "dijkstra.stdin.txt").read_text(encoding="utf-8"),
        "filename": "dijkstra.cpp",
        "title": "最短路径",
        "description": "载入 Judge0 IDE 的 C++ 默认程序和输入，观察三个图上的最短路径输出。",
        "source": "Judge0 IDE",
        "upstream": UPSTREAM,
    }
