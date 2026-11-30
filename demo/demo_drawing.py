"""Manual check: draw with the mouse (left button held).
c = clear, u = undo, 1-4 = colour, t = next thickness, q = quit."""
import cv2

from whiteboard.drawing import PEN_PRESETS, THICKNESS_PRESETS, Canvas, Pen


def main() -> None:
    canvas = Canvas(1280, 720)
    colors = [pen.color_bgr for pen in PEN_PRESETS.values()]
    thicknesses = list(THICKNESS_PRESETS.values())
    state = {"color": colors[0], "thickness_index": 1}

    def on_mouse(event, x, y, flags, _param):
        pen = Pen(state["color"], thicknesses[state["thickness_index"]])
        if event == cv2.EVENT_LBUTTONDOWN:
            canvas.begin_stroke(pen, (x, y))
        elif event == cv2.EVENT_MOUSEMOVE and flags & cv2.EVENT_FLAG_LBUTTON:
            canvas.add_point((x, y))
        elif event == cv2.EVENT_LBUTTONUP:
            canvas.end_stroke()

    window = "drawing demo"
    cv2.namedWindow(window)
    cv2.setMouseCallback(window, on_mouse)
    while True:
        cv2.imshow(window, canvas.render())
        key = cv2.waitKey(15) & 0xFF
        if key == ord("q"):
            break
        if key == ord("c"):
            canvas.clear()
        elif key == ord("u"):
            canvas.undo()
        elif key == ord("t"):
            state["thickness_index"] = (state["thickness_index"] + 1) % len(thicknesses)
        elif ord("1") <= key < ord("1") + len(colors):
            state["color"] = colors[key - ord("1")]
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()