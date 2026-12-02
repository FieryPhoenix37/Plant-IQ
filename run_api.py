#!/usr/bin/env python
"""Start the Plant IQ API server.

Run from the repository root:
    python run_api.py

The server listens on http://localhost:8000.
Interactive API docs at http://localhost:8000/docs.
"""
import sys
from pathlib import Path

# Add src/ to the Python path so `import api`, `import vineyard` etc. work
sys.path.insert(0, str(Path(__file__).parent / "src"))

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        reload_dirs=[str(Path(__file__).parent / "src")],
    )
