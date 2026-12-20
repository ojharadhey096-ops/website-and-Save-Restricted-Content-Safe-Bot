# safe_repo/core/func.py — re-exports the top-level func module
import os
import sys

_core_dir = os.path.dirname(os.path.abspath(__file__))
_parent_dir = os.path.dirname(_core_dir)
_repo_root = os.path.dirname(_parent_dir)
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

from func import *  # noqa: F401, F403
from func import (  # noqa: F401
    parse_telegram_link,
    set_progress_sticker_file_id,
    get_deathnote_sticker_cache,
    fetch_deathnote_sticker_set,
)
