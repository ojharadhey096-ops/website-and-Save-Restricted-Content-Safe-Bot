# safe_repo/core/get_func.py - alias the top-level get_func module
import sys

import get_func as _get_func

sys.modules[__name__] = _get_func
