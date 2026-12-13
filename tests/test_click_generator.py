from whiteboard.common.types import ClickKind, PointerSample
from whiteboard.input import ClickGenerator, KeyBindings, RawKeyEvent


def pointer(xy=(640.0, 360.0)) -> PointerSample:
    return PointerSample(timestamp=0.0, visible=True, image_xy=None, board_xy=xy, confidence=1.0)


def down(key, t) -> RawKeyEvent:
    return RawKeyEvent(key=key, pressed=True, timestamp=t)


def up(key, t) -> RawKeyEvent:
    return RawKeyEvent(key=key, pressed=False, timestamp=t)


def test_left_key_gives_left_click_at_pointer_position():
    click = ClickGenerator().translate(down("n", 10.0), pointer((100.0, 200.0)))
    assert click is not None
    assert click.kind is ClickKind.LEFT
    assert click.board_xy == (100.0, 200.0)
    assert click.timestamp == 10.0


def test_right_key_gives_right_click():
    click = ClickGenerator().translate(down("p", 10.0), pointer())
    assert click is not None and click.kind is ClickKind.RIGHT


def test_unbound_key_gives_none():
    assert ClickGenerator().translate(down("x", 10.0), pointer()) is None


def test_key_release_gives_none():
    assert ClickGenerator().translate(up("n", 10.0), pointer()) is None


def test_no_pointer_position_gives_none():
    assert ClickGenerator().translate(down("n", 10.0), pointer(xy=None)) is None


def test_bounce_is_ignored_then_a_later_tap_is_accepted():
    gen = ClickGenerator()
    assert gen.translate(down("n", 10.00), pointer()) is not None
    gen.translate(up("n", 10.02), pointer())
    assert gen.translate(down("n", 10.05), pointer()) is None        # 0.05 s later: bounce
    gen.translate(up("n", 10.06), pointer())
    assert gen.translate(down("n", 10.40), pointer()) is not None    # 0.35 s after the bounce


def test_debounce_is_per_button():
    gen = ClickGenerator()
    assert gen.translate(down("n", 10.00), pointer()) is not None
    assert gen.translate(down("p", 10.05), pointer()) is not None    # other button, not blocked


def test_two_quick_taps_with_a_release_between_give_two_clicks():
    gen = ClickGenerator()
    assert gen.translate(down("n", 10.0), pointer()) is not None
    gen.translate(up("n", 10.1), pointer())
    assert gen.translate(down("n", 10.3), pointer()) is not None     # 0.3 s: a real second tap


def test_held_key_auto_repeat_gives_a_single_click():
    gen = ClickGenerator()
    clicks = [gen.translate(down("n", 10.0 + 0.03 * i), pointer()) for i in range(10)]
    assert sum(c is not None for c in clicks) == 1


def test_real_remote_long_press_gives_one_click():
    """Timeline measured on the real remote: 0.51 s before the first repeat, then every ~0.031 s."""
    gen = ClickGenerator(KeyBindings(left_click="page_down", right_click="page_up"))
    times = [14.299, 14.808] + [14.808 + 0.0313 * i for i in range(1, 18)]
    clicks = [gen.translate(down("page_down", t), pointer()) for t in times]
    assert sum(c is not None for c in clicks) == 1
    gen.translate(up("page_down", 15.336), pointer())
    assert gen.translate(down("page_down", 27.907), pointer()) is not None   # next press works


def test_lost_key_up_does_not_block_the_button_forever():
    gen = ClickGenerator()
    assert gen.translate(down("n", 10.0), pointer()) is not None
    assert gen.translate(down("n", 12.0), pointer()) is not None     # no up in between, 2 s later


def test_int_code_and_uppercase_are_understood():
    gen = ClickGenerator()
    assert gen.translate(down(110, 10.0), pointer()) is not None     # 110 = ord("n")
    assert gen.translate(down("P", 10.0), pointer()) is not None


def test_custom_bindings():
    gen = ClickGenerator(KeyBindings(left_click="a", right_click="b"))
    assert gen.translate(down("n", 10.0), pointer()) is None
    assert gen.translate(down("a", 10.0), pointer()).kind is ClickKind.LEFT

def lost(t, xy=(640.0, 360.0)) -> PointerSample:
    """Hand lost (after the hold period) but the last position is still stored."""
    return PointerSample(timestamp=t, visible=False, image_xy=None, board_xy=xy, confidence=0.0)


def test_click_just_after_the_hand_is_lost_still_works():
    gen = ClickGenerator()
    gen.observe(PointerSample(10.0, True, None, (100.0, 200.0), 1.0))
    click = gen.translate(down("n", 10.3), lost(10.3, (100.0, 200.0)))
    assert click is not None and click.board_xy == (100.0, 200.0)


def test_click_long_after_the_hand_is_lost_is_ignored():
    gen = ClickGenerator()
    gen.observe(PointerSample(10.0, True, None, (100.0, 200.0), 1.0))
    assert gen.translate(down("n", 12.0), lost(12.0, (100.0, 200.0))) is None


def test_click_with_a_hand_never_seen_visible_is_ignored():
    assert ClickGenerator().translate(down("n", 10.0), lost(10.0)) is None
