# safe_repo/modules/yt.py - re-export the top-level yt module
import sys

import yt as _yt

sys.modules[__name__] = _yt
