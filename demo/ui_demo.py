"""Demo of the interface only: no camera, no projector, no remote needed.

Run from the repository root:
    python demo/ui_demo.py                  # the mouse is the pointer
    python demo/ui_demo.py --fullscreen
    python demo/ui_demo.py --tour out_dir   # save a picture of each screen and exit

n = left click (Next), p = right click (Previous), q = quit. Escape leaves the presentation,
then quits.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PyQt6.QtWidgets import QApplication

from whiteboard.app.qt_app import main as run_app
from whiteboard.ui.desktop_app.main_window import MainWindow


def tour(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    window = MainWindow()
    window.resize(1280, 720)
    window.show()
    for name in ("home", "draw", "courses", "images", "graphs", "settings"):
        window.go(name)
        app.processEvents()
        window.grab().save(str(folder / f"{name}.png"))
    window.close()
    print(f"saved 6 pictures in {folder}")


def main(argv: list[str]) -> None:
    if argv[:1] == ["--tour"] and len(argv) == 2:
        tour(Path(argv[1]))
    else:
        run_app(["--mode", "dev", "--input", "keyboard", *argv])


if __name__ == "__main__":
    main(sys.argv[1:])
