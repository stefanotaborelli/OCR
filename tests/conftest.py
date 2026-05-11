"""pytest configuration: add project root to sys.path so 'import script' works."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
