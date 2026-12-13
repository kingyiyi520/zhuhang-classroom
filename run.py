"""Launch the local classroom. Optional --open opens it in the user's browser."""
import argparse
import json
import threading
import time
import webbrowser
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

import uvicorn


def ready(url):
    try:
        with build_opener(ProxyHandler({})).open(url + "api/health", timeout=1) as response:
            return json.load(response).get("app") == "zhuhang"
    except (OSError, ValueError, URLError):
        return False


def show_when_ready(url):
    for _ in range(40):
        if ready(url):
            webbrowser.open(url)
            return
        time.sleep(.25)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    url = f"http://127.0.0.1:{args.port}/"
    if ready(url):
        if args.open:
            webbrowser.open(url)
    else:
        if args.open:
            threading.Thread(target=show_when_ready, args=(url,), daemon=True).start()
        uvicorn.run("app.main:app", host="127.0.0.1", port=args.port, log_level="warning")

