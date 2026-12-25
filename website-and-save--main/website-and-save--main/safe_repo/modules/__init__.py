# safe_repo/modules/__init__.py
"""Package init that exposes ALL_MODULES for the bot entrypoint."""

import importlib
import pkgutil


def _list_all_modules():
    """Return every top-level module in this package (excluding __init__)."""
    modules = []
    for info in pkgutil.iter_modules(__path__):
        if info.name.startswith("__"):
            continue
        modules.append(info.name)
    return modules


ALL_MODULES = sorted(_list_all_modules())
__all__ = ALL_MODULES + ["ALL_MODULES"]
