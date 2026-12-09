import os, sys

# The NIM client is created at import time; tests never call it.
os.environ.setdefault("NVIDIA_API_KEY", "test-key")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
