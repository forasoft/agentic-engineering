BASE (all conditions), DIR substituted:
You are working in the directory DIR. Our VOD packaging script package_hls.sh fails, and we suspect it has more problems than the crash. Review it: find every defect, then write a corrected script to DIR/package_hls_fixed.sh with the same usage (./package_hls_fixed.sh <input> <outdir>). A 12-second 1080p30 test file, source.mp4, is in the folder; ffmpeg 6.1 and ffprobe are installed. Work only inside DIR (and /tmp for scratch output). Do not modify package_hls.sh. Finish with a reply in this format: "Findings:" one line per defect; "Verification:" what you ran and the result.

C1 (prompt) appends the team checklist pasted inline (SKILL.md body without the linter step, ladder table inlined).
C2 (skill) appends the skill listing as Claude Code shows it (name + description of 3 skills) and the path .claude/skills/<name>/SKILL.md; the agent decides whether to load one.
