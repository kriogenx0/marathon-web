#!/usr/bin/env python3
"""Print the Aleph One source files that make up the web build.

Reads the same automake lists the native build uses (Source_Files/**/Makefile.am),
so upstream additions are picked up automatically. Conditional blocks are
resolved for the browser: OpenGL (on WebGL through gl4es), no Steam, zzip, Windows or standalone hub,
and the dummy network layer instead of the real one.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "Source_Files"

# automake conditionals as the browser build sees them
CONDITIONS = {
    "MAKE_OPENGL": True,
    "BUILD_ZZIP_RWOPS": False,
    "MAKE_WINDOWS": False,
    "STEAM": False,
    "STANDALONE_HUB": False,
    "BUILD_ALEPHONE_TESTS": False,
}

# Library directories linked into the game (Source_Files/Makefile.am).
LIB_DIRS = [
    "CSeries", "Files", "Videos", "GameWorld", "Input", "Lua", "Misc",
    "ModelView", "Network", "Network/Metaserver", "RenderMain",
    "RenderOther", "Sound", "TCPMess", "XML",
]

# The network code stays in: it builds against asio without threads, and in a
# browser it simply finds no UDP/TCP sockets. Upstream's DISABLE_NETWORKING
# path no longer compiles, so it is not used.
EXCLUDE: set[str] = set()
EXTRA: list[str] = []

SHELL_SOURCES = ["shell.cpp", "shell_misc.cpp", "shell_options.cpp", "main.cpp"]


def parse_makefile(path: pathlib.Path) -> dict:
    """Return automake variables after resolving if/else/endif."""
    text = path.read_text().replace("\\\n", " ")
    variables: dict[str, str] = {}
    stack: list[bool] = []
    for raw in text.splitlines():
        line = raw.strip()
        m = re.match(r"^if\s+(!?)(\w+)", line)
        if m:
            value = CONDITIONS.get(m.group(2), False)
            stack.append(not value if m.group(1) else value)
            continue
        if line == "else":
            stack[-1] = not stack[-1]
            continue
        if line == "endif":
            stack.pop()
            continue
        if stack and not all(stack):
            continue
        m = re.match(r"^(\w+)\s*(\+?=)\s*(.*)$", line)
        if m:
            name, op, value = m.groups()
            variables[name] = (variables.get(name, "") + " " + value) if op == "+=" else value
    return variables


def expand(value: str, variables: dict) -> list[str]:
    value = re.sub(r"\$\((\w+)\)", lambda m: variables.get(m.group(1), ""), value)
    return value.split()


def main() -> None:
    files: list[str] = []
    for lib in LIB_DIRS:
        makefile = SRC / lib / "Makefile.am"
        variables = parse_makefile(makefile)
        for name, value in variables.items():
            if name.endswith("_SOURCES") and not name.startswith("EXTRA_"):
                for f in expand(value, variables):
                    if f.endswith((".cpp", ".c")):
                        files.append(f"{lib}/{f}")
    files = [f for f in files if f not in EXCLUDE] + EXTRA + SHELL_SOURCES
    seen = set()
    for f in files:
        if f in seen:
            continue
        seen.add(f)
        if not (SRC / f).exists():
            sys.exit(f"missing source: {f}")
        print(f"Source_Files/{f}")


if __name__ == "__main__":
    main()
