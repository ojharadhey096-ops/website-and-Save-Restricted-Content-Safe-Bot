# safe_repo/core/workers.py - re-export the top-level worker module
from workers import *  # noqa: F401,F403
from workers import _command_names_from_filter
