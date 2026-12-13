"""Starts the Qt interface with the main project's configuration (config/default.yaml)."""
from __future__ import annotations

import argparse
import os
import sys

from PyQt6.QtCore import QProcess, Qt
from PyQt6.QtWidgets import QApplication, QMessageBox

from whiteboard.ui.desktop_app.main_window import MainWindow

from .config import REPO_ROOT, AppConfig, load_config
from .pointer import DemoSetupError
from .qt_bridge import QtBridge
from .startup import apply_overrides


class SmartBoardWindow(MainWindow):
    """The interface unchanged, plus calibration and camera started from its Settings page."""

    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self.config = config
        self._calibration: QProcess | None = None
        self.bridge = QtBridge(self, config)
        self.set_status("Camera: inactive (mouse pointer)")

    def set_status(self, text: str) -> None:
        self.pages["settings"].calibration_status.setText(text)

    def start_camera(self) -> None:
        if self._calibration is not None:  # the calibration script is using the camera
            return
        try:
            self.bridge.start_camera()
        except DemoSetupError as error:
            self.set_status("Camera: inactive")
            QMessageBox.critical(self, "Camera", str(error))
            return
        self.set_status("Camera: hand tracking active")

    def stop_camera(self) -> None:
        self.bridge.stop_camera()
        self.set_status("Camera: inactive (mouse pointer)")

    def start_camera_calibration(self) -> None:
        """Run the project's projector calibration, then start hand tracking."""
        if self._calibration is not None:
            return
        self.bridge.stop_camera()  # the calibration script needs the camera
        config, screens = self.config, QApplication.screens()
        index = config.render.monitor_index or (1 if len(screens) > 1 else 0)
        screen = screens[min(index, len(screens) - 1)]
        size = f"{config.board.width}x{config.board.height}"
        args = [str(REPO_ROOT / "demo" / "calibrate_projector.py"),
                "--camera", str(config.camera.get("source", 0)),
                "--width", str(config.camera.get("width", 1280)),
                "--height", str(config.camera.get("height", 720)),
                "--board-width", str(config.board.width), "--board-height", str(config.board.height),
                "--projector-size", size,
                "--projector-x", str(screen.geometry().x()), "--projector-y", str(screen.geometry().y())]
        if len(screens) == 1:
            args.append("--windowed")
        if config.calibration.wall_mode:
            args.append("--wall")
        if config.calibration.projector_file is None:
            args.append("--board-only")
        if config.calibration.intrinsics_file is None:
            args.append("--no-intrinsics")
        else:
            args += ["--intrinsics", config.calibration.intrinsics_file]
        process = self._calibration = QProcess(self)
        process.setWorkingDirectory(str(REPO_ROOT))
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        process.finished.connect(self._calibration_done)
        self.set_status("Calibration running... (if the board is not found, click its 4 corners; then ENTER = accept, ESC = reject)")
        process.start(sys.executable, args)

    def _calibration_done(self, code: int, _status) -> None:
        output = bytes(self._calibration.readAll()).decode(errors="replace")
        self._calibration = None
        if code == 3:  # EXIT_REJECTED of demo/calibrate_projector.py
            self.set_status("Calibration rejected: nothing saved, start it again")
            return
        if code != 0:
            self.set_status("Calibration failed")
            QMessageBox.critical(self, "Calibration", output[-1500:])
            return
        self.start_camera()

    def closeEvent(self, event) -> None:
        self.bridge.close()
        super().closeEvent(event)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Smart Interactive Whiteboard")
    parser.add_argument("--mode", choices=("dev", "demo"), help="demo = start the camera at once")
    parser.add_argument("--input", choices=("keyboard", "remote"), help="n / p keys or the remote")
    parser.add_argument("--no-projector", action="store_true", help="demo mode on one screen")
    parser.add_argument("--windowed", action="store_true", help="normal window instead of full screen")
    args = parser.parse_args(argv)
    config = apply_overrides(load_config(), mode=args.mode, input_backend=args.input,
                             no_projector=args.no_projector)
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    # System file dialogs cannot receive the clicks of the remote: use the Qt ones.
    app.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)
    try:
        window = SmartBoardWindow(config)
    except DemoSetupError as error:
        raise SystemExit(f"Cannot start: {error}") from error
    window.show() if args.windowed else window.showFullScreen()
    if config.mode == "demo":
        window.start_camera()
    code = app.exec()
    if window.bridge.stuck:  # camera thread never came back: do not wait for it at exit
        os._exit(code)
    sys.exit(code)