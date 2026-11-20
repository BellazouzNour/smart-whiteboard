# Remote control: observed key codes

*Required deliverable: the report must document the two detected codes and the event-to-click mapping.*
Owner: Interaction (subsystem 05).

## How to identify the codes

1. Plug in the remote's USB receiver.
2. Run the helper script (to be written by the owner of 05): `python scripts/identify_remote_keys.py`.
3. Press each button several times and note what the script prints.
4. Check that the key arrives even when the app window is not focused (needed with the projector).

## Observed values

| Button (label on remote) | Event type seen by the OS | Key name | Key code | Mapped to |
|--------------------------|---------------------------|----------|----------|-----------|
| Next                     | _TODO_ | _TODO_ | _TODO_ | Left click  |
| Previous                 | _TODO_ | _TODO_ | _TODO_ | Right click |

## Notes

- Remote model: _TODO_
- Operating system and backend used (`pynput`, `cv2.waitKey`, ...): _TODO_
- Does the remote send key-down only, or key-down + key-up? _TODO_
- Auto-repeat behaviour when a button is held: _TODO_
