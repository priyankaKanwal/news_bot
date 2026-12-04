import os

# Modules under test read API keys at import time; tests never call the APIs.
os.environ.setdefault("GOOGLE_API_KEY", "test-key")
os.environ.setdefault("JINA_API_KEY", "test-key")
