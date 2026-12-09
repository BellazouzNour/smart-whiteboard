"""Tests for French text: native OpenCV glyphs when available, our own accents otherwise.

Most tests force the fallback (as if the installed OpenCV only knew ASCII), so they check
the same thing on every OpenCV version.
"""

import numpy as np
import pytest

import whiteboard.common.drawing.text as text_mod
from whiteboard.common.drawing import draw_text, text_size
from whiteboard.common.drawing.glyphs import can_compose, split_accent

SCALE, THICK = 1.5, 2


@pytest.fixture
def ascii_only(monkeypatch):
    """Pretend that the OpenCV font only knows ASCII (like OpenCV 4.x)."""
    monkeypatch.setattr(text_mod, "_native", lambda ch: ord(ch) < 127)


def render(s, h=120, w=300, x=20, y=30):
    frame = np.zeros((h, w, 3), dtype=np.uint8)
    draw_text(frame, s, (x, y), SCALE, (255, 255, 255), THICK)
    return frame


def ink_rows(frame):
    rows = np.flatnonzero(frame.any(axis=(1, 2)))
    return int(rows[0]), int(rows[-1])


# ---- helpers ------------------------------------------------------------------
def test_split_accent_and_can_compose():
    assert split_accent("é") == ("e", "\u0301")
    assert split_accent("ç") == ("c", "\u0327")
    assert split_accent("e") is None and split_accent("ж") is None
    assert can_compose("é") and can_compose("²") and can_compose("√")
    assert not can_compose("e") and not can_compose("ж")


def test_native_check_is_true_for_ascii_and_cached():
    assert text_mod._native("a") and text_mod._native(" ")
    assert text_mod._native("é") == text_mod._native("é")  # same answer each time


# ---- accents (fallback forced) --------------------------------------------------
def test_acute_adds_ink_above_the_letter(ascii_only):
    plain, accent = render("e"), render("é")
    top_plain, _ = ink_rows(plain)
    top_accent, _ = ink_rows(accent)
    assert top_accent < top_plain  # the mark is above the letter
    assert accent.sum() > plain.sum()


def test_grave_is_different_from_acute(ascii_only):
    assert not np.array_equal(render("é"), render("è"))


def test_circumflex_and_diaeresis_draw_something_above(ascii_only):
    for ch in ("ê", "â", "ô", "û", "ë", "ï", "î"):
        frame = render(ch)
        assert frame.any(), ch
    assert ink_rows(render("ê"))[0] < ink_rows(render("e"))[0]


def test_cedilla_goes_below_the_baseline(ascii_only):
    _, bottom_plain = ink_rows(render("c"))
    _, bottom_cedilla = ink_rows(render("ç"))
    assert bottom_cedilla > bottom_plain


def test_uppercase_accent_clears_the_capital(ascii_only):
    assert ink_rows(render("É"))[0] < ink_rows(render("E"))[0]


def test_accented_letter_is_as_wide_as_its_base_letter(ascii_only):
    for accented, plain in (("é", "e"), ("à", "a"), ("ç", "c"), ("ô", "o")):
        assert text_size(accented, SCALE, THICK)[0] == text_size(plain, SCALE, THICK)[0]


def test_whole_french_sentence_has_the_width_of_its_letters(ascii_only):
    w_fr = text_size("théorème", SCALE, THICK)[0]
    w_plain = text_size("theoreme", SCALE, THICK)[0]
    # Same letters; each piece of text is measured (and rounded) separately: a few pixels at most.
    assert abs(w_fr - w_plain) <= 8


# ---- maths signs ------------------------------------------------------------------
@pytest.mark.parametrize("ch", ["²", "³", "√", "×", "°"])
def test_math_signs_are_drawn(ascii_only, ch):
    assert render(ch).any()
    assert text_size(ch, SCALE, THICK)[0] > 0


def test_superscript_two_is_smaller_than_a_normal_two(ascii_only):
    assert text_size("²", SCALE, THICK)[0] < text_size("2", SCALE, THICK)[0]
    _, bottom_sq = ink_rows(render("²"))
    _, bottom_2 = ink_rows(render("2"))
    assert bottom_sq < bottom_2  # raised: it ends higher than the normal digit


# ---- punctuation replaced by ASCII -------------------------------------------------
def test_typographic_apostrophe_and_dashes_become_ascii(ascii_only):
    assert text_size("l’eau", SCALE, THICK) == text_size("l'eau", SCALE, THICK)
    assert text_size("a−b", SCALE, THICK) == text_size("a-b", SCALE, THICK)
    assert text_size("œuf", SCALE, THICK)[0] == text_size("oeuf", SCALE, THICK)[0]


# ---- robustness ------------------------------------------------------------------
def test_unknown_character_does_not_crash(ascii_only):
    assert render("a ж b").any()


def test_empty_string_and_mixed_text(ascii_only):
    assert not render("").any()
    assert render("BC² = AB² + AC² → √25 = 5").any()


def test_center_anchor_with_accents(ascii_only):
    frame = np.zeros((100, 300, 3), dtype=np.uint8)
    draw_text(frame, "éé", (150, 50), SCALE, (255, 255, 255), THICK, "center")
    ys, xs = np.nonzero(frame[:, :, 0])
    assert abs(xs.mean() - 150) < 8 and abs(ys.mean() - 50) < 15


def test_drawing_near_the_border_is_clipped_without_crash(ascii_only):
    frame = np.zeros((40, 60, 3), dtype=np.uint8)
    draw_text(frame, "éçà²√", (-10, -5), SCALE, (255, 255, 255), THICK)
    draw_text(frame, "éçà²√", (50, 30), SCALE, (255, 255, 255), THICK)


# ---- with the real font (whatever the OpenCV version) ------------------------------
def test_french_text_always_draws_something_with_the_real_font():
    assert render("Théorème de Pythagore").any()
    assert text_size("é", SCALE, THICK)[0] > 0
