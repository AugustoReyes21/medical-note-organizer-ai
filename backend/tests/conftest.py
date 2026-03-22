from __future__ import annotations

import sys
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["DEMO_MODE"] = "true"
os.environ.pop("OPENAI_API_KEY", None)
