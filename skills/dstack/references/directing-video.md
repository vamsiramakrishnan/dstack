# Directing video

Begin with the frame that changes the viewer’s mind. Draw it beside the opening frame. If the difference needs a caption, move the camera, change the action or choose another moment. For a hand-built scene, drive both frames from the same state. For a generated shot, describe what survives the action as carefully as what changes.

## The last footprint

An outgoing tide can erase a trace. The smallest proof is a footprint and one unmoving stone. Keep the stone in frame so the audience can rule out a cut to another patch of sand.

| Time | Picture | Editorial decision |
| --- | --- | --- |
| 0.00–0.80 s | A bare footprint crosses a rake of low light. A dark pebble sits above the heel. | Stay still long enough to see the toes. |
| 0.80–2.50 s | A narrow sheet of water enters from screen left, fills the heel and passes the toes. | Keep the advancing edge in focus. The contact carries the story. |
| 2.50–4.50 s | The water draws back toward screen left. Wet sand replaces the print. | Let the same edge reverse. A cut here would hide the evidence. |
| 4.50–5.00 s | The last beads drain away. The pebble is still above the empty patch. | Let the eye return to the heel. |
| 5.00–6.00 s | Hold the last frame for twenty frames at 20 fps. | Cut on the absence. A return to frame one would undo the point. |

For a longer sequence, try a wide shot of tracks approaching the shore first. Keep the sea on the left. Cut closer as the first ripple enters, matching its direction and position across the cut. After the hold, a wide shot with a gap in the path changes how we read the opening. Drop the wide shots if six seconds already tell the story.

## Make one shot

Save this as `media_spec.json`. A shot asks for one continuous take. The optional `prompt` sets the look. Each of the five direction fields should describe something a viewer can verify.

```json
{
  "bundle_mode": "assets",
  "videos": {
    "footprint": {
      "mode": "shot",
      "prompt": "Slate-blue shore at dawn. Low amber light catches the raised edges of wet sand.",
      "opening": "One footprint, heel to screen left, toes to the right. A dark pebble above the heel. Give the print the first 0.8 seconds.",
      "action": "Water advances left to right, filling the print by 2.5 seconds, then drains back to the left by 4.5 seconds. Let the last beads settle.",
      "ending": "An unbroken plane of wet sand where the toes and heel were. The pebble remains.",
      "camera": "Locked overhead close-up. Keep the entire footprint and the advancing edge in focus.",
      "continuity": "Hold the pebble at the upper left, the shadow angle fixed, and the shoreline on the left throughout.",
      "duration_sec": 5,
      "hold_sec": 1
    }
  }
}
```

From the dstack skill directory, preview the timing offline.

```sh
python3 scripts/dstack_cli.py world-media shore --spec media_spec.json
```

The local WebM moves a marker through the take, then holds. Use it to check the edit length. The report includes `timing_only` and the compiled `direction` for review. To request footage after approval, add `--backend gemini`. A live shot requests one clip. The model receives the timing as direction. Verify its interpretation before delivery.

`duration_sec` covers the take, in whole seconds from 3 to 8. `hold_sec` adds a freeze of the last frame, in steps of 0.05 seconds. The defaults are 4 and 1. The encoder keeps the opening, outputs muted WebM at 20 fps and adds the hold locally. Use a plain string such as `"ripples": "Reflected light rippling across a wall"` for repeating atmosphere. The live loop encoder blends the beginning into the end.

## Review the cut

Play once at delivery size, muted, with labels and controls hidden. Ask someone seeing it cold what disappeared and how they know it was the same beach. If they can only describe the water, inspect the first and last frames together. Make the difference visible before adding sound.

Capture the opening, contact, reversal, reveal and hold from the encoded file. This command samples the six-second example. Use the same timestamps on a hand-authored timeline, scrubbing forward and back to check that the same state returns.

```sh
ffmpeg -i shore/assets/video/footprint.webm \
  -vf "select='eq(n,0)+eq(n,16)+eq(n,50)+eq(n,90)+eq(n,99)+eq(n,119)',scale=320:-2,tile=3x2" \
  -frames:v 1 review.png
```

Compare the pebble and shadow across all six frames. Reject an unexplained jump, a camera move that hides the contact, or a final frame that starts restoring the footprint. For a loop, watch the seam three times instead. The movement should cross it without a flash or a change of direction.
