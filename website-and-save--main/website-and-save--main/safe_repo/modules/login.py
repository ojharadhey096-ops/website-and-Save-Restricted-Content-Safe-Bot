# safe_repo/modules/login.py - package alias for the top-level login module
import sys

import login as _login

sys.modules[__name__] = _login
