"""Read the GitHub source snapshots assembled inside this workspace."""

import json
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent / "upstream"
MANIFEST = ROOT / "manifest.json"
PAGE_SIZE = 120
TEXT_LIMIT = 120_000


class SnapshotError(ValueError):
    def __init__(self, message, status=404):
        super().__init__(message)
        self.status = status


def catalog():
    if not MANIFEST.is_file():
        return {"projects": [], "supplements": []}
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8-sig"))
    return {
        key: [item for item in manifest.get(key, []) if (ROOT / item["folder"]).is_dir()]
        for key in ("projects", "supplements")
    }


def repository_root(project_id):
    data = catalog()
    item = next((item for group in data.values() for item in group if item["id"] == project_id), None)
    if not item:
        raise SnapshotError("这个项目的源码尚未下载。")
    base = (ROOT / item["folder"]).resolve()
    if not base.is_relative_to(ROOT.resolve()):
        raise SnapshotError("项目目录超出了源码范围。")
    return base


def locate(project_id, value):
    base = repository_root(project_id)
    relative = PurePosixPath(value)
    if relative.is_absolute() or ".." in relative.parts or "\\" in value or ":" in value or "\0" in value:
        raise SnapshotError("请选择仓库内的文件或目录。", 400)
    if ".git" in relative.parts:
        raise SnapshotError("请选择源码文件。")
    target = base.joinpath(*relative.parts).resolve()
    if not target.is_relative_to(base) or not target.exists():
        raise SnapshotError("找不到该文件或目录。")
    return base, target


def list_files(project_id, path, offset):
    base, directory = locate(project_id, path)
    if not directory.is_dir():
        raise SnapshotError("这个路径不是目录。", 400)
    rows = []
    for entry in directory.iterdir():
        if entry.name == ".git" or entry.is_symlink() or not entry.resolve().is_relative_to(base):
            continue
        is_directory = entry.is_dir()
        rows.append({
            "name": entry.name,
            "path": entry.relative_to(base).as_posix(),
            "kind": "directory" if is_directory else "file",
        })
    rows.sort(key=lambda row: (row["kind"] != "directory", row["name"].casefold()))
    return {"path": "" if directory == base else directory.relative_to(base).as_posix(),
            "items": rows[offset:offset + PAGE_SIZE], "total": len(rows), "offset": offset, "pageSize": PAGE_SIZE}


def read_file(project_id, path):
    base, file = locate(project_id, path)
    if not file.is_file():
        raise SnapshotError("这个路径不是普通文件。", 400)
    with file.open("rb") as stream:
        data = stream.read(TEXT_LIMIT + 1)
    try:
        code = data[:TEXT_LIMIT].decode("utf-8-sig", errors="ignore" if len(data) > TEXT_LIMIT else "strict")
    except UnicodeDecodeError as exc:
        raise SnapshotError("该文件不是 UTF-8 文本，可从本地源码目录打开。", 415) from exc
    if "\0" in code:
        raise SnapshotError("这是二进制文件，可从本地源码目录打开。", 415)
    return {"path": file.relative_to(base).as_posix(), "name": file.name, "code": code,
            "truncated": len(data) > TEXT_LIMIT}
