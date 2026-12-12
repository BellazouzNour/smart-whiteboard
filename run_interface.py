"""Start the interface from the repository root: python run_interface.py [--mode demo] [...]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from whiteboard.app.qt_app import main

if __name__ == "__main__":
    main()
