"""Optional connector to a school's Judge0 CE instance, configured by the operator."""
import base64
import json
import os
import re
import time
from urllib.request import ProxyHandler, Request, build_opener

URL = os.getenv("CLASSROOM_JUDGE0_URL", "").rstrip("/")
LABEL = {"python": "Python", "c": "C", "cpp": "C++", "java": "Java", "javascript": "JavaScript"}
SERVICE = build_opener(ProxyHandler({}))


def request(path, payload=None):
    headers = {"Content-Type": "application/json"}
    token = os.getenv("CLASSROOM_JUDGE0_TOKEN")
    if token:
        headers["X-Auth-Token"] = token
    data = json.dumps(payload).encode() if payload is not None else None
    with SERVICE.open(Request(URL + path, data=data, headers=headers), timeout=5) as resp:
        return json.load(resp)


def languages():
    selected = {}
    for item in request("/languages"):
        name = item["name"]
        for key, label in LABEL.items():
            if not name.startswith(label + " ("):
                continue
            numbers = tuple(map(int, re.findall(r"\d+", name)))
            if key == "python" and numbers[:1] != (3,):
                continue
            if key == "javascript" and "Node.js" not in name:
                continue
            if key not in selected or numbers > selected[key][0]:
                selected[key] = (numbers, item["id"])
    return {key: value[1] for key, value in selected.items()}


def encoded(text):
    return base64.b64encode(text.encode()).decode()


def decoded(value):
    return base64.b64decode(value or "").decode("utf-8", "replace")[:8193]


def execute(language, code, cases):
    choices = languages()
    if language not in choices:
        raise ValueError("Language unavailable on selected Judge0 instance")
    base = {"source_code": encoded(code), "language_id": choices[language], "cpu_time_limit": 3,
            "wall_time_limit": 6, "enable_network": False}
    # The expected output remains on the classroom server.
    tokens = [request("/submissions?base64_encoded=true", {**base, "stdin": encoded(c["stdin"] + "\n")})["token"]
              for c in cases]
    ok = {"code": 0, "stderr": "", "timeout": False}
    runs = []
    deadline = time.monotonic() + 28
    for token in tokens:
        while time.monotonic() < deadline:
            result = request("/submissions/" + token + "?base64_encoded=true&fields=status,stdout,stderr,compile_output,time")
            status = result["status"]["id"]
            if status > 2:
                break
            time.sleep(.18)
        else:
            raise TimeoutError("Judge0 deadline")
        if status == 6:
            return {"compile": {**ok, "code": 1, "stderr": decoded(result.get("compile_output"))}, "runs": []}
        if status >= 13:
            raise ValueError("Judge0 execution unavailable")
        out = decoded(result.get("stdout"))
        runs.append({"code": 0 if status in (3, 4) else 1, "timeout": status == 5,
                     "stdout": out[:8192], "truncated": len(out) > 8192,
                     "stderr": decoded(result.get("stderr")), "ms": round(float(result.get("time") or 0) * 1000)})
    return {"compile": ok, "runs": runs}

