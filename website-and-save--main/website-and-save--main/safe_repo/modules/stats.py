# safe_repo/modules/stats.py - re-export the top-level stats module
import sys

import stats as _stats

sys.modules[__name__] = _stats
