# safe_repo/modules/start.py - re-export the top-level start module
import sys

import start as _start

sys.modules[__name__] = _start
