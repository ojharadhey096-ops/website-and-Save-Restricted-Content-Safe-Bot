# safe_repo/modules/archive.py - re-export the top-level archive module
import sys

import archive as _archive

sys.modules[__name__] = _archive
