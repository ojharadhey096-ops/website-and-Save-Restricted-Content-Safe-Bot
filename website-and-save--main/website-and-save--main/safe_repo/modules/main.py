# safe_repo/modules/main.py - re-export the top-level main module
import sys

import main as _main

sys.modules[__name__] = _main
