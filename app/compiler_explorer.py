"""A local adapter for GCC assembly using Compiler Explorer's source mapping.

The GAS .file and .loc parsing below is adapted from Compiler Explorer:
  lib/parsers/asm-parser.ts, Copyright (c) 2015, Compiler Explorer Authors
  lib/parsers/source-line-handler.ts, Copyright (c) 2025, Compiler Explorer Authors
See vendor/compiler_explorer/LICENSE for redistribution terms and disclaimer.
"""

import re
from pathlib import Path

ROOT = Path(__file__).with_name("vendor") / "compiler_explorer"
UPSTREAM = "https://github.com/compiler-explorer/compiler-explorer/tree/6ae257786442e59f8e6a87a51676fa458050a402"
OPTIMIZATIONS = ("O0", "O1", "O2")

FILE_TAG = re.compile(r'^\s*\.(?:cv_)?file\s+(\d+)\s+"([^"]+)"(\s+"([^"]+)")?.*')
SOURCE_TAG = re.compile(r"^\s*\.loc\s+(\d+)\s+(\d+)\s+(.*)")
MAIN_SOURCE = re.compile(r"<stdin>|^-$|example\.[^/]+$|<source>")
DIRECTIVE = re.compile(r"^\s*(\.[a-zA-Z_.][a-zA-Z0-9_.]*)")
HIDDEN_DIRECTIVES = {".file", ".loc", ".ident", ".type", ".size", ".globl", ".global", ".local",
                     ".text", ".data", ".section", ".pushsection", ".popsection", ".align", ".p2align"}
DEBUG_SECTIONS = (".debug_", ".zdebug_", ".note.GNU-stack", ".eh_frame")
DEBUG_LABELS = (".LFB", ".LFE", ".LBB", ".LBE", ".LVL", ".LASF", ".LCFI", ".Ltext", ".Letext", ".Ldebug_")
ROW_LIMIT = 400


def examples():
    return {"c": (ROOT / "default.c").read_text(encoding="utf-8"),
            "cpp": (ROOT / "default.cpp").read_text(encoding="utf-8")}


def _record_source_file(files, match):
    first, second = match[2], match[4]
    if second and not second.startswith("/"):
        files[int(match[1])] = first + "/" + second
    else:
        files[int(match[1])] = second or first


def _extract_rows(assembly, source):
    files = {}
    rows = []
    line_number = column = None
    in_debug_section = False
    sections = []
    source_length = len(source.split("\n"))

    for row in assembly.splitlines():
        text = row.strip()
        if not text or text.startswith("#"):
            continue
        if match := FILE_TAG.match(row):
            _record_source_file(files, match)
            continue
        if match := SOURCE_TAG.match(row):
            location = int(match[2])
            file = files.get(int(match[1]), "")
            line_number = location if MAIN_SOURCE.search(file) and 1 <= location <= source_length else None
            position = re.match(r"\d+", match[3])
            column = (int(position[0]) or None) if position and line_number else None
            continue

        directive_match = DIRECTIVE.match(row)
        directive = directive_match[1] if directive_match else ""
        if directive == ".pushsection":
            sections.append(in_debug_section)
        if directive in {".section", ".pushsection"}:
            in_debug_section = text[len(directive):].lstrip().lstrip('"').startswith(DEBUG_SECTIONS)
        elif directive == ".popsection":
            in_debug_section = sections.pop() if sections else False
        elif directive in {".text", ".data"}:
            in_debug_section = False
        if directive == ".cfi_endproc":
            line_number = column = None
        if (in_debug_section or directive in HIDDEN_DIRECTIVES or directive.startswith(".cfi_")
                or text.startswith(DEBUG_LABELS)):
            continue
        if len(rows) >= ROW_LIMIT:
            return rows, True
        label = text.endswith(":")
        rows.append({"text": row.rstrip().expandtabs(4), "line": None if label else line_number,
                     "column": None if label else column})

    return rows, False


def result(raw, code):
    compilation = raw["compile"]
    failed = bool(compilation["code"] or compilation["timeout"])
    rows, cropped = _extract_rows(raw.get("assembly", ""), code) if not failed else ([], False)
    return {
        "lines": rows,
        "diagnostics": compilation["stderr"],
        "failed": failed,
        "timeout": compilation["timeout"],
        "truncated": cropped or raw.get("assembly_truncated", False),
        "source": "Compiler Explorer",
    }
