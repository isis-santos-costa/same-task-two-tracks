# conftest.py ---------------------------------------------------------------------------------------------

import os, sys

for p in reversed(os.environ.get('SRC_PATHS', '').split(os.pathsep)):
    if p and p not in sys.path:
        sys.path.insert(0, p)
sys.path.insert(0, os.getcwd())
