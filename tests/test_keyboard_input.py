from whiteboard.input import WindowKeyboardInput


def make():
    return WindowKeyboardInput(clock=lambda: 5.0)


def test_feed_gives_a_press_then_a_release_once():
    kb = make()
    kb.feed(110)
    events = kb.poll()
    assert [(e.key, e.pressed, e.timestamp) for e in events] == [("n", True, 5.0), ("n", False, 5.0)]
    assert kb.poll() == []                      # already consumed


def test_no_key_is_ignored():
    kb = make()
    kb.feed(-1)
    assert kb.poll() == []


def test_high_bits_are_masked():
    kb = make()
    kb.feed(0x100000 | 110)                     # modifier bits set on some platforms
    assert kb.poll()[0].key == "n"


def test_close_clears_pending_events():
    kb = make()
    kb.feed(110)
    kb.close()
    assert kb.poll() == []