# Remote control: observed key codes

*Required deliverable: the report must document the two detected codes and the event-to-click mapping.*
Owner: Interaction (subsystem 05).

## How to identify the codes

1. Plug in the remote's USB receiver.
2. Run the helper script: `python scripts/identify_remote_keys.py`.
3. Press each button several times and note what the script prints.
4. Check that the key arrives even when the app window is not focused (needed with the projector).

## Observed values

| Button (label on remote) | Event type seen by the OS | Key name | Key code (vk) | Mapped to |
|--------------------------|---------------------------|----------|---------------|-----------|
| Next                     | key-down, then key-up | `page_down` | 34 | Left click  |
| Previous                 | key-down, then key-up | `page_up`   | 33 | Right click |

Mapping follows the project statement (Next = left click, Previous = right click). In our tests the physical
left button of the remote is the one that sends `page_up` (Previous), so it gives a right click. If the team
prefers "left button = left click", swap `left_click` and `right_click` in `KeyBindings`; no code change is needed.

Two other buttons exist and are ignored by the application:

| Button | Keys sent |
|--------|-----------|
| blank screen button | `b` |
| full screen button    | `shift` + `f5`, sent together |

## Observed behaviour

| Measurement | Value |
|-------------|-------|
| Short press (key-down to key-up) | about 0.15 to 0.28 s |
| Long press: delay before the first repeat | about 0.51 s |
| Long press: interval between repeats | about 0.031 s |
| Key-up during the repeats | none, a single key-up when the button is released |
| Keys seen when another window has the focus | yes (global listener) |

Consequence for the code: a key-down that arrives while the button is still down (no key-up since the previous
one) is an auto-repeat and does not give a new click. A short bounce filter (`debounce_s`, 0.15 s) removes
double events.

## Notes

- Remote model: Wireless presenter 2.4GHZ
- Operating system and backend used: Windows, `pynput` (global keyboard listener)
- The keys are observed, not blocked: the key also reaches the window that has the focus. During the demo the
  application window must have the focus, otherwise Page Down / Page Up also scroll the other window.
- The repeat delay (0.51 s) is a Windows setting and can differ on another computer. The code does not depend
  on it, because repeats are detected with the missing key-up.