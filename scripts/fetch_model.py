"""Download and verify the official Qwen GGUF into this project's model directory."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
from pathlib import Path
import shutil
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
NAME = "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"
URLS = ["https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/main/" + NAME,
        "https://modelscope.cn/models/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/master/" + NAME]
SIZE = 1117320768
DIGEST = "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046"
BLOCK = 8 * 1024 * 1024
PARTS = ROOT / ".cache" / "model-parts"
TARGET = ROOT / ".runtime" / "models" / "qwen2.5-coder-1.5b-q4.gguf"


def fetch(offset):
    end = min(offset + BLOCK, SIZE) - 1
    part = PARTS / str(offset)
    if part.is_file() and part.stat().st_size == end - offset + 1:
        return part
    for attempt in range(5):
        url = URLS[attempt % len(URLS)] + f"?download=true&chunk={offset}&attempt={attempt}"
        request = Request(url, headers={"Range": f"bytes={offset}-{end}", "User-Agent": "ClassroomModelSetup/1"})
        try:
            with urlopen(request, timeout=45) as resp:
                if resp.headers.get("Content-Range") != f"bytes {offset}-{end}/{SIZE}":
                    raise OSError("Invalid byte range")
                data = resp.read(BLOCK + 1)
            if len(data) != end - offset + 1:
                raise OSError("Incomplete block")
            part.write_bytes(data)
            return part
        except OSError:
            if attempt == 4:
                raise
            time.sleep(attempt + 1)


def verified(path):
    if not path.is_file() or path.stat().st_size != SIZE:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == DIGEST


def main():
    if verified(TARGET):
        print("Model already verified.")
        return
    PARTS.mkdir(parents=True, exist_ok=True)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    offsets = list(range(0, SIZE, BLOCK))
    with ThreadPoolExecutor(max_workers=10) as pool:
        jobs = [pool.submit(fetch, off) for off in offsets]
        for i, job in enumerate(as_completed(jobs), 1):
            job.result()
            if i % 15 == 0 or i == len(jobs):
                print(f"{i}/{len(jobs)} blocks", flush=True)
    staged = TARGET.with_suffix(".assembled")
    with staged.open("wb") as output:
        for off in offsets:
            with (PARTS / str(off)).open("rb") as part:
                shutil.copyfileobj(part, output)
    if not verified(staged):
        raise ValueError("Model checksum mismatch")
    staged.replace(TARGET)
    for off in offsets:
        (PARTS / str(off)).unlink()
    print("Model SHA256 verified.")


if __name__ == "__main__":
    main()

