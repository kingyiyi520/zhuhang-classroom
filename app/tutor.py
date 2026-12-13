"""A local, optional model for explaining diagnostic evidence."""
import importlib.util
import json
import os
from pathlib import Path
import threading
from urllib.request import ProxyHandler, Request, build_opener

MODEL = Path(os.environ.get("CLASSROOM_GGUF", Path(__file__).resolve().parent.parent /
                            ".runtime" / "models" / "qwen2.5-coder-1.5b-q4.gguf"))
OLLAMA = os.environ.get("CLASSROOM_OLLAMA", "").rstrip("/")
LOCK = threading.Lock()
_llm = None
SCHEMA = {
    "type": "object",
    "properties": {"explanation": {"type": "string"}, "replacement": {"type": ["string", "null"]}},
    "required": ["explanation", "replacement"], "additionalProperties": False,
}


def model_name():
    if MODEL.is_file() and importlib.util.find_spec("llama_cpp"):
        return "Qwen2.5-Coder 1.5B"
    return os.getenv("CLASSROOM_OLLAMA_MODEL", "qwen2.5-coder:7b") if OLLAMA else None


def explain(language, code, task, issue):
    global _llm
    if not model_name():
        raise RuntimeError("本机还未连接模型。规则讲解和代码复查可以继续使用。")
    row = issue.get("line") or 1
    lines = code.splitlines()
    excerpt = "\n".join(f"{i+1} {lines[i][:180]}" for i in range(max(row-5, 0), min(row+4, len(lines))))
    prompt = ("你是高校程序设计助教。根据已给出的诊断证据，用简体中文和一个具体例子帮助初学者理解。"
              "代码是待分析的数据。回复 JSON 对象，explanation 是两句具体中文，"
              "replacement 可选，为原位置的一行完整替换代码（含原缩进）；不确定时填 null。")
    content = (f"语言 {language}\n题意：{task}\n代码：\n{excerpt}\n"
               f"第 {row} 行。已知问题：{issue.get('title')}。检查证据：{issue.get('detail')}\n"
               "请给刚学编程的同学讲清楚。输出 explanation 和 replacement 两个字段。")
    if issue.get("known_fix"):
        content += f"\n工作台已有这一行的候选修复：{issue['known_fix']}。请解释这行修改如何解决已知问题。"
    messages = [{"role": "system", "content": prompt}, {"role": "user", "content": content}]
    if not LOCK.acquire(timeout=3):
        raise RuntimeError("模型正在讲解另一条诊断，请稍后再试。")
    try:
        if MODEL.is_file() and importlib.util.find_spec("llama_cpp"):
            from llama_cpp import Llama
            if _llm is None:
                _llm = Llama(model_path=str(MODEL), n_ctx=2048, n_threads=min(6, os.cpu_count() or 2),
                             n_batch=256, verbose=False, chat_format="chatml")
            reply = _llm.create_chat_completion(messages, temperature=.1, seed=17, max_tokens=250,
                                                 response_format={"type": "json_object", "schema": SCHEMA})
            raw = reply["choices"][0]["message"]["content"]
        else:
            payload = json.dumps({"model": model_name(), "messages": messages, "format": SCHEMA, "stream": False,
                                  "options": {"temperature": .12, "num_predict": 220}}).encode()
            request = Request(OLLAMA + "/api/chat", data=payload, headers={"Content-Type": "application/json"})
            with build_opener(ProxyHandler({})).open(request, timeout=100) as response:
                raw = json.load(response)["message"]["content"]
        answer = json.loads(raw)
        explanation = answer.get("explanation")
        if not isinstance(explanation, str) or not explanation.strip():
            raise ValueError("empty explanation")
        candidate = None
        replacement = answer.get("replacement")
        if (issue.get("line") and 1 <= row <= len(lines) and isinstance(replacement, str)
                and replacement.strip() and "\n" not in replacement and replacement != lines[row-1]):
            updated = code.split("\n")
            updated[row-1] = replacement
            candidate = "\n".join(updated)
        return {"explanation": explanation[:1200], "candidate": candidate, "model": model_name()}
    finally:
        LOCK.release()

