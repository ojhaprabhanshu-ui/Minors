"""Development entry point for the Flask AI service."""
import os
import sys
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SERVICE_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(SERVICE_DIR)

from dotenv import load_dotenv

load_dotenv(BACKEND_DIR / ".env")

from app import app

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("AI_PORT", "5001")), debug=False)
