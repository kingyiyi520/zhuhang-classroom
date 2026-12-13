"""Shared language capabilities, file associations, and editor modes."""

NATIVE_DIAGNOSTIC_LANGUAGES = ("python", "c", "cpp", "java", "javascript")


def _language(name, filename, toolchain, *, monaco=None, extensions=(), diagnostics="toolchain", courses=True):
    extension = filename.rsplit(".", 1)[1].lower()
    return {
        "name": name, "file": filename, "ext": extension, "extensions": [extension, *extensions],
        "monaco": monaco, "toolchain": toolchain,
        "capabilities": {"run": True, "diagnostics": diagnostics, "courses": courses},
    }


LANGUAGES = {
    "python": _language("Python", "main.py", "Python 3", monaco="python", diagnostics="static"),
    "c": _language("C", "main.c", "GCC", monaco="c", extensions=("h",), diagnostics="static"),
    "cpp": _language("C++", "main.cpp", "G++", monaco="cpp", extensions=("cc", "cxx", "hpp"), diagnostics="static"),
    "java": _language("Java", "Main.java", "OpenJDK", monaco="java", diagnostics="static"),
    "javascript": _language("JavaScript", "main.js", "Node.js", monaco="javascript", extensions=("cjs",), diagnostics="static"),
    "typescript": _language("TypeScript", "main.ts", "TypeScript / Node.js", monaco="typescript"),
    "go": _language("Go", "main.go", "Go", monaco="go"),
    "rust": _language("Rust", "main.rs", "rustc", monaco="rust"),
    "csharp": _language("C#", "Main.cs", "Mono / mcs", monaco="csharp"),
    "php": _language("PHP", "main.php", "PHP CLI", monaco="php"),
    "ruby": _language("Ruby", "main.rb", "Ruby", monaco="ruby"),
    "lua": _language("Lua", "main.lua", "Lua", monaco="lua"),
    "bash": _language("Bash", "main.sh", "GNU Bash", monaco="shell", extensions=("bash",)),
    "perl": _language("Perl", "main.pl", "Perl", monaco="perl", extensions=("pm",), diagnostics="runtime"),
    "sql": _language("SQL (SQLite)", "main.sql", "SQLite", monaco="sql", diagnostics="runtime", courses=False),
    "r": _language("R", "main.r", "GNU R", monaco="r"),
    "kotlin": _language("Kotlin", "Main.kt", "Kotlin / OpenJDK", monaco="kotlin"),
    "scala": _language("Scala", "Main.scala", "Scala / OpenJDK", monaco="scala"),
    "fortran": _language("Fortran", "main.f90", "GNU Fortran", monaco="plaintext"),
    "pascal": _language("Pascal", "main.pas", "Free Pascal", monaco="pascal", extensions=("pp",)),
    "haskell": _language("Haskell", "Main.hs", "GHC", monaco="plaintext"),
    "tcl": _language("Tcl", "main.tcl", "Tcl", monaco="tcl", diagnostics="runtime"),
    "awk": _language("AWK", "main.awk", "mawk", monaco="plaintext"),
}
