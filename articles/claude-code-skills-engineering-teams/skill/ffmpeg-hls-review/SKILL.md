---
name: ffmpeg-hls-review
description: Reviews and fixes ffmpeg commands and scripts that package video into HLS (multi-bitrate ABR ladders, var_stream_map, master playlists, segment settings). Use when someone asks to review, debug or write an ffmpeg HLS/ABR packaging command, or when an HLS packaging job fails or players stall on rendition switches. Not for live WebRTC, DASH-only packaging or general video editing.
---

# ffmpeg HLS packaging review

Goal: return a list of concrete defects and a corrected command that actually runs.

## Procedure
1. Find the ffmpeg invocation (it may be inside a shell script with line continuations).
2. Run the linter first. It is deterministic and catches the mechanical defects:
   `python3 scripts/hls_lint.py <file> --fps <source fps>`
   If you do not know the fps, probe it: `ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of csv=p=0 <input>`.
3. Read every ERROR and WARN line. Do not repeat INFO lines as defects; mention them as optional.
4. Review what the linter cannot judge (see the checklist below): codec profile and level for the target devices, audio layout, playlist type, encryption, naming.
5. Write the corrected command. Change only what a finding requires; keep the author's structure.
6. If ffmpeg is available, run the corrected command on a short input and re-run the linter on it. Report both results.

## Checklist (what the linter does not cover)
- H.264 profile/level fit the lowest target device; 8-bit yuv420p for broad playback.
- One audio rendition shared by all variants is usually enough for VOD; separate audio per variant only if bitrates differ.
- `-hls_playlist_type vod` for VOD, `event` for growing recordings.
- Segment duration 4 to 6 s for VOD (Apple's authoring spec recommends 6 s); keyframe interval must divide it exactly.
- Bitrate per rung follows resolution; see references/ladder.md for a starting ladder.

## Output format
- `Findings:` one line per defect: what is wrong, why it breaks playback or packaging, the fix.
- `Corrected command:` in a code block.
- `Verification:` what you ran and what it printed. Say plainly if you could not run anything.
