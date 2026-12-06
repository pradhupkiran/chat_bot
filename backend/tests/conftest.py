import os
import sys

# make `import app...` work when running pytest from the backend/ dir or repo root
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
