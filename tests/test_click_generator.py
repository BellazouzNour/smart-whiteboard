from whiteboard.common.types import ClickKind, PointerSample
from whiteboard.input import ClickGenerator, KeyBindings, RawKeyEvent


def pointer(xy=(640.0, 360.0)) -> PointerSample:
    return PointerSample(timestamp=0.0, visible=True, image_xy=None, board_xy=xy, confidence=1.0)


def press(key, t, pressed=True) -> RawKeyEvent:
    return RawKeyEvent(key=key, pressed=pressed, timestamp=t)


def test_left_key_gives_left_click_at_pointer_position():
    click = ClickGenerator().translate(press("n", 10.0), pointer((100.0, 200.0)))
    assert click is not None
    assert click.kind is ClickKind.LEFT
    assert click.board_xy == (100.0, 200.0)
    assert click.timestamp == 10.0


def test_right_key_gives_right_click():
    click = ClickGenerator().translate(press("p", 10.0), pointer())
    assert click is not None and click.kind is ClickKind.RIGHT


def test_unbound_key_gives_none():
    assert ClickGenerator().translate(press("x", 10.0), pointer()) is None


def test_key_release_gives_none():
    assert ClickGenerator().translate(press("n", 10.0, pressed=False), pointer()) is None


def test_no_pointer_position_gives_none():
    assert ClickGenerator().translate(press("n", 10.0), pointer(xy=None)) is None


def test_second_press_inside_debounce_is_ignored_then_accepted_later():
    gen = ClickGenerator()
    assert gen.translate(press("n", 10.00), pointer()) is not None
    assert gen.translate(press("n", 10.05), pointer()) is None      # too soon
    assert gen.translate(press("n", 10.40), pointer()) is not None  # 0.35 s after the last press


def test_debounce_is_per_button():
    gen = ClickGenerator()
    assert gen.translate(press("n", 10.00), pointer()) is not None
    assert gen.translate(press("p", 10.05), pointer()) is not None  # other button, not blocked


def test_held_key_auto_repeat_gives_a_single_click():
    gen = ClickGenerator()
    clicks = [gen.translate(press("n", 10.0 + 0.03 * i), pointer()) for i in range(10)]
    assert sum(c is not None for c in clicks) == 1


def test_int_code_and_uppercase_are_understood():
    gen = ClickGenerator()
    assert gen.translate(press(110, 10.0), pointer()) is not None   # 110 = ord("n")
    assert gen.translate(press("P", 10.0), pointer()) is not None


def test_custom_bindings():
    gen = ClickGenerator(KeyBindings(left_click="a", right_click="b"))
    assert gen.translate(press("n", 10.0), pointer()) is None
    assert gen.translate(press("a", 10.0), pointer()).kind is ClickKind.LEFT