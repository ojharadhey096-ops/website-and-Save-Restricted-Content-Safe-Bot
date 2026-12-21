# safe_repo/modules/plans.py - re-export the top-level plans module
import sys

import plans as _plans

sys.modules[__name__] = _plans
