# safe_repo/modules/gcast.py - re-export the top-level gcast module
import sys

import gcast as _gcast

sys.modules[__name__] = _gcast
