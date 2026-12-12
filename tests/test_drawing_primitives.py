import numpy as np

from whiteboard.drawing import draw_disk, draw_line

RED = (0, 0, 255)


def blank(h=50, w=80):
    return np.zeros((h, w, 3), np.uint8)


def painted(img):
    return np.any(img != 0, axis=2)


def test_disk_covers_center_and_stays_inside_radius():
    img = blank()
    draw_disk(img, (40, 25), 5, RED)
    mask = painted(img)
    assert mask[25, 40] and mask[25, 45] and mask[20, 40]
    assert not mask[25, 46] and not mask[25, 34]
    assert not mask[29, 44]            # corner of the bounding square: distance > 5


def test_disk_radius_zero_is_one_pixel():
    img = blank()
    draw_disk(img, (10, 10), 0, RED)
    assert painted(img).sum() == 1


def test_disk_near_corner_is_clipped_without_error():
    img = blank()
    draw_disk(img, (0, 0), 6, RED)
    assert painted(img)[0, 0]


def test_disk_fully_outside_does_nothing():
    img = blank()
    draw_disk(img, (500, 500), 6, RED)
    assert painted(img).sum() == 0


def test_horizontal_line_has_no_gap_and_includes_endpoints():
    img = blank()
    draw_line(img, (10, 20), (60, 20), RED, 1)
    mask = painted(img)
    assert mask[20, 10:61].all()
    assert mask.sum() == 51


def test_diagonal_line_includes_both_endpoints_and_is_continuous():
    img = blank()
    draw_line(img, (5, 5), (45, 35), RED, 1)
    mask = painted(img)
    assert mask[5, 5] and mask[35, 45]
    for x in range(5, 46):             # every column between the endpoints has a pixel
        assert mask[:, x].any()


def test_thick_line_is_wider_than_thin_line():
    thin, thick = blank(), blank()
    draw_line(thin, (10, 20), (60, 20), RED, 1)
    draw_line(thick, (10, 20), (60, 20), RED, 7)
    assert painted(thick).sum() > 3 * painted(thin).sum()


def test_line_partly_outside_is_clipped_without_error():
    img = blank()
    draw_line(img, (-20, 10), (30, 10), RED, 3)
    assert painted(img)[10, 0]


def test_line_with_same_endpoints_is_a_point():
    img = blank()
    draw_line(img, (12, 12), (12, 12), RED, 1)
    assert painted(img).sum() == 1