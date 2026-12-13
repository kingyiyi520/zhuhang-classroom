"""Build a clean, relocatable Windows x64 ZIP from the production frontend."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parent.parent
FILE_NAMES = ("部署说明.md", "README.md", "启动工作台.cmd", "deploy.py", "run.py", "requirements.txt")
PROJECT_FOLDERS = ("app", "sandbox", "dist")


def ignore_project_files(_folder, names):
    return {name for name in names if name == "__pycache__" or name.endswith(".pyc")}


def copy_runtime(destination):
    base = Path(sys.base_prefix)
    destination.mkdir(parents=True)
    for path in base.iterdir():
        if path.is_file() and (path.suffix == ".dll" or path.name in ("python.exe", "LICENSE.txt")):
            shutil.copy2(path, destination)
    shutil.copytree(base / "DLLs", destination / "DLLs", ignore=ignore_project_files)

    def library_filter(folder, names):
        ignored = ignore_project_files(folder, names)
        if Path(folder) == base / "Lib":
            ignored |= {"site-packages", "test", "ensurepip", "idlelib", "tkinter", "turtledemo"}
        return ignored

    shutil.copytree(base / "Lib", destination / "Lib", ignore=library_filter)
    subprocess.run([
        sys.executable, "-m", "pip", "install", "--only-binary=:all:", "--no-compile",
        "--target", str(destination / "Lib" / "site-packages"),
        "-r", str(ROOT / "requirements.txt"),
    ], check=True)
    subprocess.run([str(destination / "python.exe"), "-s", "-B", "-c",
                    "import fastapi, uvicorn, tree_sitter, friendly_traceback"], check=True)


def copy_frontend_licenses(destination):
    lock = json.loads((ROOT / "package-lock.json").read_text(encoding="utf-8"))
    for name, package in lock["packages"].items():
        if not name or package.get("dev"):
            continue
        dependency = ROOT / name
        if not dependency.is_dir():
            continue
        for path in dependency.iterdir():
            if path.is_file() and path.name.lower().startswith(("license", "copying", "notice")):
                target = destination / name.removeprefix("node_modules/") / path.name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)


def package(archive):
    if (sys.platform != "win32" or sys.version_info[:2] != (3, 12)
            or struct.calcsize("P") != 8 or platform.machine().lower() not in ("amd64", "x86_64")):
        raise RuntimeError("打包需要 Windows x64 上的 Python 3.12。")
    if not (ROOT / "dist" / "index.html").is_file():
        raise RuntimeError("请先运行 npm ci 和 npm run build。")
    archive = archive.resolve()
    archive.parent.mkdir(parents=True, exist_ok=True)
    staged_archive = archive.with_suffix(".zip.part")
    with tempfile.TemporaryDirectory(dir=archive.parent) as temporary:
        package_root = Path(temporary) / "逐行"
        package_root.mkdir()
        for name in FILE_NAMES:
            shutil.copy2(ROOT / name, package_root)
        for name in PROJECT_FOLDERS:
            shutil.copytree(ROOT / name, package_root / name, ignore=ignore_project_files)
        copy_frontend_licenses(package_root / "frontend-licenses")
        python_runtime = package_root / "runtime" / "python"
        copy_runtime(python_runtime)
        pip_launchers = python_runtime / "Lib" / "site-packages" / "bin"
        with ZipFile(staged_archive, "w", compression=ZIP_DEFLATED, compresslevel=6) as zip_file:
            for path in sorted(package_root.rglob("*")):
                if path.is_file() and path.suffix != ".pyc" and not path.is_relative_to(pip_launchers):
                    zip_file.write(path, path.relative_to(package_root.parent))
    with ZipFile(staged_archive) as zip_file:
        corrupt = zip_file.testzip()
        if corrupt:
            raise RuntimeError(f"部署包校验失败 {corrupt}")
    staged_archive.replace(archive)
    with archive.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{checksum}  {archive.name}\n", encoding="ascii")
    print(f"{archive}\nSHA-256 {checksum}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    package(parser.parse_args().archive)
