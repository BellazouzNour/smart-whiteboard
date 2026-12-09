from types import SimpleNamespace

from whiteboard.common.types import ClickKind, PointerSample
from whiteboard.input import (
    ClickGenerator,
    GlobalKeyListener,
    KeyBindings,
    pynput_key_to_name,
)


class FakeListener:
    """Stands in for pynput.keyboard.Listener: tests call on_press / on_release by hand."""

    def __init__(self, on_press, on_release):
        self.on_press, self.on_release = on_press, on_release
        self.started = self.stopped = False

    def start(self):
        self.started = True

    def stop(self):
        self.stopped = True


def make():
    holder = {}

    def factory(on_press, on_release):
        holder["listener"] = FakeListener(on_press, on_release)
        return holder["listener"]

    return GlobalKeyListener(clock=lambda: 7.0, listener_factory=factory), holder["listener"]


def key(**attrs):
    return SimpleNamespace(**attrs)


def test_special_key_uses_its_name():
    assert pynput_key_to_name(key(name="page_down", value=key(vk=34))) == "page_down"


def test_character_key_is_lowercased():
    assert pynput_key_to_name(key(char="N", vk=78)) == "n"


def test_key_without_name_or_char_falls_back_to_vk():
    assert pynput_key_to_name(key(char=None, vk=166)) == "vk_166"


def test_listener_is_started_and_stopped():
    gl, fake = make()
    assert fake.started
    gl.close()
    assert fake.stopped


def test_press_and_release_become_events_in_order():
    gl, fake = make()
    fake.on_press(key(name="page_down"))
    fake.on_release(key(name="page_down"))
    events = gl.poll()
    assert [(e.key, e.pressed, e.timestamp) for e in events] == [
        ("page_down", True, 7.0), ("page_down", False, 7.0)]


def test_poll_empties_the_queue_and_never_blocks():
    gl, fake = make()
    assert gl.poll() == []
    fake.on_press(key(char="n"))
    assert len(gl.poll()) == 1
    assert gl.poll() == []


class BrokenKey:
    @property
    def name(self):
        raise RuntimeError("cannot read this key")


def test_unreadable_key_event_does_not_raise():
    gl, fake = make()
    fake.on_press(BrokenKey())          # must not propagate: it would stop the pynput thread
    assert gl.poll() == []


def test_remote_keys_become_clicks_through_click_generator():
    gl, fake = make()
    gen = ClickGenerator(KeyBindings(left_click="page_down", right_click="page_up"))
    pointer = PointerSample(0.0, True, None, (300.0, 200.0), 1.0)
    fake.on_press(key(name="page_down"))
    fake.on_press(key(name="page_up"))
    clicks = [gen.translate(e, pointer) for e in gl.poll()]
    assert [c.kind for c in clicks] == [ClickKind.LEFT, ClickKind.RIGHT]
    assert clicks[0].board_xy == (300.0, 200.0)