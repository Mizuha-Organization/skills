import sys
from pathlib import Path

# Make `scripts.*` importable (package_skill.py imports `scripts.quick_validate`).
SKILL_CREATOR_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_CREATOR_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_CREATOR_DIR))
