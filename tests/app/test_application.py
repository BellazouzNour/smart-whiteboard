"""Tests for the application in dev mode, without any window (``update`` / ``render`` are called directly)."""

import time
from pathlib import Path

import numpy as np
import pytest

from whiteboard.app import AppConfig, Application, CalibrationFiles
from whiteboard.common.types import ClickEvent, ClickKind, PointerSample

ASSETS = Path(__file__).resolve().parents[2] / "assets"


@pytest.fixture
def app(tmp_path):
    return Application(
        AppConfig(),
        lesson_dirs=[ASSETS / "lessons"],
        import_dir=tmp_path / "imported",
        chooser=lambda: None,
    )


def pointer(xy, visible=True) -> PointerSample:
    return PointerSample(time.monotonic(), visible, None, xy, 1.0)


def center(app: Application, control_id: str) -> tuple[float, float]:
    control = next(c for c in app.ui.controls_for(app.ui.screen) if c.id == control_id)
    return control.rect.x + control.rect.w / 2, control.rect.y + control.rect.h / 2


def left(app: Application, xy) -> list[str]:
    return app.click(ClickEvent(ClickKind.LEFT, xy, time.monotonic()))


def right(app: Application, xy) -> list[str]:
    return app.click(ClickEvent(ClickKind.RIGHT, xy, time.monotonic()))


def test_demo_mode_without_calibration_says_what_to_do(tmp_path):
    from whiteboard.app import CalibrationFiles, DemoSetupError

    config = AppConfig(
        mode="demo", calibration=CalibrationFiles(str(tmp_path / "board.json"), None)
    )
    with pytest.raises(DemoSetupError, match="calibrate_projector"):
        Application(config)


def test_demo_mode_uses_the_remote_keys_and_dev_mode_the_keyboard_keys():
    assert AppConfig().active_bindings.left_click == "n"
    demo = AppConfig(mode="demo")
    assert (demo.active_bindings.left_click, demo.active_bindings.right_click) == (
        "page_down",
        "page_up",
    )


def test_every_screen_renders_a_board_sized_frame(app):
    for icon in ("draw", "images", "lesson", "settings"):
        left(app, center(app, icon))
        frame = app.render(pointer((640.0, 360.0)))
        assert frame.shape == (720, 1280, 3)
        left(app, center(app, "home"))
    assert app.ui.screen == "desktop"


def test_remote_key_clicks_at_the_pointer_position(app):
    app.input_source.feed(ord("n"))  # dev: the left button of the remote is the 'n' key
    app.update(pointer(center(app, "draw")), app.input_source.poll())
    assert app.ui.screen == "draw"


def test_drawing_with_click_to_start_and_click_to_stop(app):
    left(app, center(app, "draw"))
    area = app.ui.content_area
    start = (area.x + 100.0, area.y + 100.0)
    left(app, start)  # pen down
    assert app.workspace.canvas is not None and app.workspace.canvas.is_drawing
    for dx in range(0, 200, 10):
        app.update(pointer((start[0] + dx, start[1] + dx / 2)), [])
    left(app, (start[0] + 200, start[1] + 100))  # pen up
    assert not app.workspace.canvas.is_drawing
    frame = app.render(pointer((10.0, 10.0)))
    ink = app.workspace.canvas.render()
    assert ink.any()
    region = frame[area.y : area.y + area.h, area.x : area.x + area.w]
    assert np.array_equal(region[ink.any(axis=2)], ink[ink.any(axis=2)])


def test_pen_uses_the_color_and_thickness_chosen_in_the_interface(app):
    left(app, center(app, "draw"))
    left(app, center(app, "color_red"))
    left(app, center(app, "stroke_thick"))
    area = app.ui.content_area
    left(app, (area.x + 50.0, area.y + 50.0))
    pixel = app.workspace.canvas.render()[50, 50]
    assert tuple(int(v) for v in pixel) == (70, 70, 235)  # "red" of ui.COLORS


def test_leaving_the_canvas_lifts_the_pen(app):
    left(app, center(app, "draw"))
    area = app.ui.content_area
    left(app, (area.x + 50.0, area.y + 50.0))
    app.update(pointer((5.0, 5.0)), [])  # outside the canvas
    assert not app.workspace.canvas.is_drawing


def test_lost_pointer_does_not_extend_the_stroke(app):
    left(app, center(app, "draw"))
    area = app.ui.content_area
    left(app, (area.x + 50.0, area.y + 50.0))
    before = app.workspace.canvas.render().copy()
    app.update(pointer((area.x + 300.0, area.y + 300.0), visible=False), [])
    assert np.array_equal(before, app.workspace.canvas.render())
    assert app.workspace.canvas.is_drawing  # still open, ready when the hand comes back


def test_clear_and_undo(app):
    left(app, center(app, "draw"))
    area = app.ui.content_area
    left(app, (area.x + 50.0, area.y + 50.0))
    left(app, (area.x + 60.0, area.y + 60.0))  # second click lifts the pen
    left(app, center(app, "undo"))
    assert not app.workspace.canvas.render().any()
    left(app, (area.x + 50.0, area.y + 50.0))
    left(app, (area.x + 60.0, area.y + 60.0))
    left(app, center(app, "clear"))
    assert not app.workspace.canvas.render().any()


def test_home_lifts_the_pen_and_keeps_the_drawing(app):
    left(app, center(app, "draw"))
    area = app.ui.content_area
    left(app, (area.x + 50.0, area.y + 50.0))
    left(app, center(app, "home"))
    assert app.ui.screen == "desktop"
    assert not app.workspace.canvas.is_drawing
    assert app.workspace.canvas.render().any()


def test_reset_clears_everything(app):
    left(app, center(app, "draw"))
    area = app.ui.content_area
    left(app, (area.x + 50.0, area.y + 50.0))
    left(app, center(app, "reset"))
    assert app.ui.screen == "desktop"
    assert not app.workspace.canvas.render().any()
    assert app.workspace.lesson.index == 0


def test_lesson_buttons_and_page_clicks(app):
    left(app, center(app, "lesson"))
    left(app, center(app, "next"))
    assert app.workspace.lesson.index == 1
    area = app.ui.content_area
    right(app, (area.x + 100.0, area.y + 100.0))  # right click on the page = previous
    assert app.workspace.lesson.index == 0
    left(app, (area.x + 100.0, area.y + 100.0))  # left click on the page = next
    assert app.workspace.lesson.index == 1


def test_image_zoom_buttons_and_clicks(app):
    left(app, center(app, "images"))
    assert app.workspace.images, "assets/images must hold at least one picture"
    app.render(pointer((640.0, 360.0)))
    left(app, center(app, "zoom_in"))
    viewer = app.workspace._image_viewer()
    assert viewer.zoom > 1.0
    left(app, center(app, "zoom_reset"))
    assert viewer.zoom == 1.0
    area = app.ui.content_area
    left(
        app, (area.x + 200.0, area.y + 200.0)
    )  # click on the picture = zoom in at that point
    assert viewer.zoom > 1.0
    right(app, (area.x + 200.0, area.y + 200.0))
    assert viewer.zoom == pytest.approx(1.0)


def test_settings_change_the_pointer_size(app):
    app.apply(["setting:pointer:large"])
    assert app.renderer.config.pointer_radius == 16
    app.apply(["app:reset"])
    assert app.renderer.config.pointer_radius == AppConfig().render.pointer_radius


def test_zoom_speed_setting_reaches_existing_viewers(app):
    left(app, center(app, "images"))
    app.render(pointer((640.0, 360.0)))
    app.apply(["setting:zoom:fast"])
    assert app.workspace._image_viewer().config.zoom_step == 2.0


def test_documents_import_cancelled_does_nothing(app):
    count = len(app.workspace.library)
    app.apply(["documents:import"])
    assert len(app.workspace.library) == count


def test_unknown_action_is_ignored(app):
    app.apply(["something:new"])  # logged, no crash


def test_pointer_lost_before_any_position_does_not_crash(app):
    frame = app.render(PointerSample(0.0, False, None, None, 0.0))
    assert frame.shape == (720, 1280, 3)


def test_step_reads_the_window_key_and_quits(app, monkeypatch):
    keys = iter([ord("n"), ord("q")])
    monkeypatch.setattr(app.renderer, "show", lambda frame: None)
    monkeypatch.setattr(app.renderer, "poll", lambda delay: next(keys))
    app.step()  # 'n' at the board center: a left click on nothing, no crash
    assert app.running
    app.step()  # 'q'
    assert not app.running


def test_keys_pressed_while_the_picker_is_open_are_dropped(tmp_path):
    def chooser():
        app.input_source.feed(ord("n"))  # a key arrives while the picker is open

    app = Application(
        AppConfig(),
        lesson_dirs=[ASSETS / "lessons"],
        import_dir=tmp_path / "imported",
        chooser=chooser,
    )
    app.apply(["documents:import"])
    assert app.input_source.poll() == []


def test_command_line_options_win_over_the_configuration_files():
    from whiteboard.app.application import apply_overrides

    config = apply_overrides(
        AppConfig(), mode="demo", input_backend="keyboard", no_projector=True
    )
    assert config.mode == "demo"
    assert config.resolved_backend == "keyboard"
    assert config.calibration.projector_file is None
    assert apply_overrides(AppConfig()) == AppConfig()  # no option: nothing changes


def test_start_up_line_tells_what_is_active():
    from whiteboard.app.application import describe

    desk = describe(
        AppConfig(
            mode="demo",
            input_backend="keyboard",
            calibration=CalibrationFiles(projector_file=None),
        )
    )
    assert "camera" in desk and "window keys" in desk and "left=n" in desk and "off" in desk
    final = describe(AppConfig(mode="demo"))
    assert "remote" in final and "left=page_down" in final and "pre-warp: on" in final
    assert "mouse" in describe(AppConfig(mode="dev"))
    assert "min_cutoff=1.2" in final and "beta=0.025" in final


def test_keyboard_backend_builds_window_keys_without_any_hardware():
    from whiteboard.app.application import build_input_source
    from whiteboard.input import WindowKeyboardInput

    source = build_input_source(AppConfig(mode="demo", input_backend="keyboard"))
    assert isinstance(source, WindowKeyboardInput)


class _FakePointer:
    def __init__(self) -> None:
        self.closed = False

    def sample(self):
        return pointer((640.0, 360.0))

    def close(self) -> None:
        self.closed = True


def test_demo_pointer_keyboard_clicks_and_plain_output_can_be_combined(monkeypatch):
    from whiteboard.app import demo_sources
    from whiteboard.app.application import build_sources
    from whiteboard.input import WindowKeyboardInput

    fake = _FakePointer()
    marker = object()
    monkeypatch.setattr(demo_sources, "build_demo_pointer", lambda config: (fake, marker))
    config = AppConfig(mode="demo", input_backend="keyboard")
    sources = build_sources(config, None)  # the renderer is only used by the dev pointer
    assert sources.pointer is fake and sources.output is marker
    assert isinstance(sources.input, WindowKeyboardInput)


def test_camera_is_released_when_the_remote_cannot_be_used(monkeypatch):
    from whiteboard.app import DemoSetupError, application, demo_sources

    fake = _FakePointer()
    monkeypatch.setattr(demo_sources, "build_demo_pointer", lambda config: (fake, None))

    def no_remote(config):
        raise DemoSetupError("no keyboard backend")

    monkeypatch.setattr(application, "build_input_source", no_remote)
    with pytest.raises(DemoSetupError):
        application.build_sources(AppConfig(mode="demo"), None)
    assert fake.closed


def test_close_releases_the_camera_first_and_the_window_last_even_if_a_part_fails(app):
    order = []

    class Part:
        def __init__(self, name, fails=False):
            self.name, self.fails = name, fails

        def close(self):
            order.append(self.name)
            if self.fails:
                raise RuntimeError("boom")

    app.pointer_source = Part("camera", fails=True)
    app.input_source = Part("remote")
    app.renderer = Part("window")
    app.close()
    assert order == ["camera", "remote", "window"]