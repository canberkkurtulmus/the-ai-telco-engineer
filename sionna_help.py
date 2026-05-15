#!/usr/bin/env python3
"""Lightweight Sionna documentation helper — no embedding server required.

Gives implementing agents direct access to Sionna's installed API docs
and module structure, mirroring the sionna_help / sionna_list tools
from the original AI Telco Engineer framework.

Usage:
    python sionna_help.py help sionna.phy.ofdm.ResourceGrid
    python sionna_help.py list sionna.phy
    python sionna_help.py list sionna.phy.ofdm
    python sionna_help.py search <keyword>     # simple keyword grep (no vector DB)

Exit code 0 on success, 1 on error.
"""

import importlib
import inspect
import sys
import re


def _resolve(symbol: str):
    """Import and return the object at dotted path `symbol`."""
    parts = symbol.split(".")
    for split in range(len(parts), 0, -1):
        mod_name = ".".join(parts[:split])
        try:
            obj = importlib.import_module(mod_name)
            for attr in parts[split:]:
                obj = getattr(obj, attr)
            return obj
        except (ImportError, AttributeError):
            continue
    raise ImportError(f"Cannot resolve: {symbol}")


def cmd_help(symbol: str) -> int:
    try:
        obj = _resolve(symbol)
    except ImportError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    try:
        sig = str(inspect.signature(obj))
        print(f"{symbol}{sig}\n")
    except (ValueError, TypeError):
        pass

    doc = inspect.getdoc(obj)
    if doc:
        print(doc)
    else:
        print("(no docstring)")
    return 0


def cmd_list(module: str) -> int:
    try:
        mod = _resolve(module)
    except ImportError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    items = [x for x in dir(mod) if not x.startswith("_")]
    if not items:
        print(f"(no public symbols in {module})")
    else:
        print("\n".join(f"  {module}.{x}" for x in items))
    return 0


def cmd_search(keyword: str) -> int:
    """Grep docstrings across all sionna submodules for `keyword`."""
    import pkgutil
    try:
        import sionna
    except ImportError:
        print("Error: sionna is not installed.", file=sys.stderr)
        return 1

    pattern = re.compile(keyword, re.IGNORECASE)
    hits: list[tuple[str, str]] = []

    modules = [("sionna", sionna)]
    for _importer, modname, _ispkg in pkgutil.walk_packages(
        sionna.__path__, prefix="sionna."
    ):
        try:
            modules.append((modname, importlib.import_module(modname)))
        except Exception:
            continue

    for modname, mod in modules:
        for attr_name, obj in inspect.getmembers(mod):
            if attr_name.startswith("_"):
                continue
            if not (inspect.isclass(obj) or inspect.isfunction(obj)):
                continue
            if getattr(obj, "__module__", None) != modname:
                continue
            doc = inspect.getdoc(obj) or ""
            full = f"{modname}.{attr_name}"
            if pattern.search(full) or pattern.search(doc):
                first_line = doc.split("\n")[0][:120] if doc else "(no doc)"
                hits.append((full, first_line))

    if not hits:
        print(f"No matches for '{keyword}'")
    else:
        for name, summary in hits[:30]:  # cap at 30 results
            print(f"  {name}\n    {summary}")
        if len(hits) > 30:
            print(f"  ... and {len(hits) - 30} more. Use a more specific keyword.")
    return 0


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 1

    command = sys.argv[1].lower()
    arg = sys.argv[2]

    if command == "help":
        return cmd_help(arg)
    elif command == "list":
        return cmd_list(arg)
    elif command == "search":
        return cmd_search(arg)
    else:
        print(f"Unknown command '{command}'. Use: help | list | search", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
