"""Application core: wires the subsystems and runs the main loop (subsystem 10).

The only package allowed to import the others. The mode (``dev`` / ``demo``) is read in ONE place,
``build_sources``; everything after it is identical in both modes.
"""

from __future__ import annotations

import argparse
import logging
import os
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.types import ClickEvent, PointerSample
from whiteboard.content import USER_LESSONS_DIR, choose_import_dialog
from whiteboard.input import (
    ClickGenerator,
    InputSource,
    RawKeyEvent,
    WindowKeyboardInput,
)
from whiteboard.rendering import Renderer, Scene
from whiteboard.ui import UIManager

from .config import AppConfig, load_config
from .pointer import (
    DemoSetupError,
    MousePointerSource,
    PointerSource,
    Sources,
    _identity,
)
from .workspace import ASSETS_DIR, Workspace

log = logging.getLogger(__name__)

POINTER_RADIUS = {
    "small": 6,
    "medium": 10,
    "large": 16,
}  # action setting:pointer:<name>


def build_input_source(config: AppConfig) -> InputSource:
    """Who gives the click events: two keys of the window, or the presentation remote."""
    if config.resolved_backend == "keyboard":
        return WindowKeyboardInput()
    try:
        from whiteboard.input import GlobalKeyListener

        return GlobalKeyListener()
    except Exception as exc:  # pynput missing, or no keyboard backend (e.g. no display)
        raise DemoSetupError(
            f"cannot listen to the remote keys: {exc} (to test without the remote: --input keyboard)"
        ) from exc


def build_sources(config: AppConfig, renderer: Renderer) -> Sources:
    """The only place where the mode is read: who provides the pointer, the clicks and the output.

    The three choices are independent: ``mode`` gives the pointer (mouse or camera + hand),
    ``input.backend`` the clicks (keyboard or remote), ``calibration.projector_file`` the output
    (pre-warped for the projector, or the plain interface on the computer screen).
    """
    if config.mode == "dev":
        pointer: PointerSource = MousePointerSource(renderer, config.board)
        output = _identity
    else:
        from .demo_sources import (
            build_demo_pointer,
        )  # heavy imports (MediaPipe) only here

        pointer, output = build_demo_pointer(config)
    try:
        clicks = build_input_source(config)
    except DemoSetupError:
        pointer.close()  # release the camera before giving up
        raise
    return Sources(pointer, clicks, output)


def describe(config: AppConfig) -> str:
    """One line that tells the person what is active (printed at start-up)."""
    keys = config.active_bindings
    if config.resolved_backend == "keyboard":
        clicks = f"window keys (left={keys.left_click}, right={keys.right_click}; the window needs the focus)"
    else:
        clicks = (
            f"presentation remote (left={keys.left_click}, right={keys.right_click})"
        )
    parts = [
        f"mode={config.mode}",
        "pointer: " + ("mouse" if config.mode == "dev" else "camera + hand"),
        "clicks: " + clicks,
    ]
    if config.mode == "demo":
        projected = config.calibration.projector_file is not None
        parts.append(
            "projector pre-warp: " + ("on" if projected else "off (computer screen)")
        )
        smoothing = config.tracker
        parts.append(f"smoothing: min_cutoff={smoothing.min_cutoff}, beta={smoothing.beta}")
    return " | ".join(parts)


def apply_overrides(
    config: AppConfig,
    *,
    mode: str | None = None,
    input_backend: str | None = None,
    no_projector: bool = False,
) -> AppConfig:
    """Command line options win over the configuration files."""
    if mode:
        config = replace(config, mode=mode)
    if input_backend:
        config = replace(config, input_backend=input_backend)
    if no_projector:
        config = replace(
            config, calibration=replace(config.calibration, projector_file=None)
        )
    return config


class Application:
    """One object that owns the subsystems. ``step`` = one iteration of the main loop."""

    def __init__(
        self,
        config: AppConfig,
        *,
        pointer_source: PointerSource | None = None,
        input_source: InputSource | None = None,
        assets_dir: Path = ASSETS_DIR,
        lesson_dirs: list[Path] | None = None,
        import_dir: Path = USER_LESSONS_DIR,
        chooser: Callable[[], Path | None] = choose_import_dialog,
    ) -> None:
        self.config = config
        self.renderer = Renderer(config.board, config.render)
        self._output = _identity  # demo: pre-warp of the frame for the projector
        if pointer_source is None or input_source is None:
            sources = build_sources(config, self.renderer)
            pointer_source = pointer_source or sources.pointer
            input_source = input_source or sources.input
            self._output = sources.output
        self.pointer_source: PointerSource = pointer_source
        self.input_source: InputSource = input_source
        self.click_generator = ClickGenerator(config.active_bindings)
        self._poll_ms = config.frame_delay_ms  # the pointer never blocks: the loop paces itself
        self.ui = UIManager(config.board)
        self.workspace = Workspace(
            config.board, self.ui, assets_dir, lesson_dirs, import_dir, chooser
        )
        self.running = True

    # ------------------------------------------------------------------ one iteration
    def step(self) -> None:
        """Sample the pointer, show a frame, read the keys, run the clicks."""
        pointer = self.pointer_source.sample()
        self.renderer.show(self._output(self.render(pointer)))
        key = self.renderer.poll(self._poll_ms)  # refreshes the window, reads one key
        if key in self.config.quit_keys:
            self.running = False
            return
        if isinstance(self.input_source, WindowKeyboardInput):
            self.input_source.feed(
                key
            )  # dev: the remote is simulated by two keys of the window
        self.update(pointer, self.input_source.poll())
        if getattr(
            self.pointer_source, "finished", False
        ):  # camera lost or video ended
            log.warning("the pointer source stopped: closing the application")
            self.running = False

    def update(self, pointer: PointerSample, events: list[RawKeyEvent]) -> None:
        """Logic of one iteration (no window needed, so it is testable)."""
        for event in events:
            click = self.click_generator.translate(event, pointer)
            if click is not None:
                self.click(click)
        self.workspace.update(pointer)

    def render(self, pointer: PointerSample | None) -> NDArray[np.uint8]:
        """The frame to display: content layer, interface, ink, pointer (drawing order of 08_ui.md)."""
        layer = self.workspace.prepare_frame()
        scene = Scene(
            layers=[layer] if layer is not None else [],
            overlays=[
                lambda frame: self.ui.draw(frame, pointer),
                self.workspace.draw_ink,
            ],
        )
        return self.renderer.compose(scene, pointer)

    # ------------------------------------------------------------------ clicks and actions
    def click(self, click: ClickEvent) -> list[str]:
        """A click goes to the interface first; if no button was hit, to the content of the window."""
        actions = self.ui.handle_click(click)
        self.apply(actions)
        if not actions:
            self.workspace.content_click(click)
        return actions

    def apply(self, actions: list[str]) -> None:
        """Interpret the actions returned by ``ui`` ('goto:draw', 'pen:red', 'zoom:in', 'app:reset'...)."""
        for action in actions:
            log.debug("action %s", action)
            if action.startswith("setting:pointer:"):
                self._set_pointer_radius(POINTER_RADIUS[action.rsplit(":", 1)[1]])
            elif action == "app:reset":
                self._set_pointer_radius(self.config.render.pointer_radius)
                self.workspace.apply(action)
            elif action == "documents:import":
                self.workspace.apply(action)  # blocks while the system picker is open
                self.input_source.poll()  # drop the keys pressed meanwhile: they were not for us
            elif not self.workspace.apply(action):
                log.warning("unknown action %r", action)

    def _set_pointer_radius(self, radius: int) -> None:
        self.renderer.config = replace(self.renderer.config, pointer_radius=radius)

    # ------------------------------------------------------------------ life cycle
    def run(self) -> None:
        """Loop until the quit key; always release the window and the input source."""
        try:
            while self.running:
                self.step()
        finally:
            self.close()

    def close(self) -> None:
        """Release the hardware first (camera and hand tracker run native threads), then the remote
        listener, and the window last. A failure in one part must not leave the others open."""
        for part in (self.pointer_source, self.input_source, self.renderer):
            try:
                part.close()
            except Exception:
                log.exception("error while closing %s", type(part).__name__)


def main(argv: list[str] | None = None) -> None:
    """Entry point: ``python -m whiteboard [--mode dev|demo] [--input keyboard|remote] [--no-projector] [--log]``."""
    parser = argparse.ArgumentParser(description="Smart Interactive Whiteboard")
    parser.add_argument(
        "--mode", choices=("dev", "demo"), help="override the mode of the config files"
    )
    parser.add_argument(
        "--input",
        choices=("keyboard", "remote"),
        help="how clicks are made: window keys (n / p) or the presentation remote",
    )
    parser.add_argument(
        "--no-projector",
        action="store_true",
        help="demo mode on the computer screen only: no pre-warp for the projector",
    )
    parser.add_argument(
        "--log", action="store_true", help="print the actions in the terminal"
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.log:  # detailed messages for our own code only, not for matplotlib & co
        logging.getLogger("whiteboard").setLevel(logging.DEBUG)
    config = apply_overrides(
        load_config(),
        mode=args.mode,
        input_backend=args.input,
        no_projector=args.no_projector,
    )
    log.info(describe(config))
    try:
        app = Application(config)
        app.run()
    except DemoSetupError as error:
        raise SystemExit(f"Cannot start: {error}") from error
    if getattr(app.pointer_source, "stuck", False):
        # The camera thread never came back: Windows would wait for it at exit. End the process now.
        logging.shutdown()
        os._exit(0)