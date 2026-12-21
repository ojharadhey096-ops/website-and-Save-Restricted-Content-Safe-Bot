# safe_repo/modules/stream.py - re-export the top-level stream module
import sys

import stream as _stream

sys.modules[__name__] = _stream
