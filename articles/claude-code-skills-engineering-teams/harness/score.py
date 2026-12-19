#!/usr/bin/env python3
"""score.py <run_dir> -> JSON: does package_hls_fixed.sh produce a correct HLS ladder?"""
import json, os, re, subprocess, sys, glob, shutil
run = os.path.abspath(sys.argv[1]); src = os.path.abspath(os.environ.get("SOURCE", "task/source.mp4"))
LINT = os.path.join(os.path.dirname(__file__), "..", "skill", "ffmpeg-hls-review", "scripts", "hls_lint.py")
fixed = os.path.join(run, "package_hls_fixed.sh")
res = {"run": os.path.basename(run), "fixed_exists": os.path.exists(fixed)}
if not res["fixed_exists"]:
    print(json.dumps(res)); sys.exit()
out = "/tmp/score_out_" + res["run"]; shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
p = subprocess.run(["bash", fixed, src, out], capture_output=True, text=True, timeout=600, cwd=out)
res["exit_code"] = p.returncode
m3u8 = glob.glob(out + "/**/*.m3u8", recursive=True)
masters = [f for f in m3u8 if "#EXT-X-STREAM-INF" in open(f).read()]
res["master_playlist"] = bool(masters)
checks = {}
if masters:
    mt = open(masters[0]).read()
    inf = re.findall(r"#EXT-X-STREAM-INF:([^\n]+)\n([^\n]+)", mt)
    checks["variants"] = len(inf)
    rungs = []
    for attrs, uri in inf:
        bw = int(re.search(r"BANDWIDTH=(\d+)", attrs).group(1))
        r = re.search(r"RESOLUTION=(\d+)x(\d+)", attrs)
        rungs.append((int(r.group(1)) * int(r.group(2)) if r else 0, bw))
    rs = sorted(rungs)
    checks["ladder_monotonic"] = all(rs[i][1] <= rs[i+1][1] for i in range(len(rs)-1))
    segs_all, durs, kf_ok, rates, nseg = [], [], True, set(), []
    base = os.path.dirname(masters[0])
    vinf = [(a_, u_) for a_, u_ in inf if "RESOLUTION=" in a_]   # video variants only (an agroup adds an audio-only entry)
    checks["video_variants"] = len(vinf)
    for attrs, uri in vinf:
        vp = os.path.join(base, uri)
        t = open(vp).read()
        segs = [l for l in t.splitlines() if l and not l.startswith("#")]
        nseg.append(len(segs))
        segs_all += [os.path.normpath(os.path.join(os.path.dirname(vp), s)) for s in segs]
        d = [float(x) for x in re.findall(r"#EXTINF:([\d.]+)", t)]
        durs.append(d)
        for s in segs[:3]:
            sp = os.path.join(os.path.dirname(vp), s)
            q = subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-read_intervals","%+#1","-show_entries","frame=key_frame","-of","csv=p=0",sp],capture_output=True,text=True)
            if q.stdout.strip()[:1] != "1": kf_ok = False
    for attrs, uri in inf:   # audio: every variant playlist incl. audio-only group
        vp = os.path.join(base, uri)
        for s in [l for l in open(vp).read().splitlines() if l and not l.startswith("#")][:3]:
            sp = os.path.join(os.path.dirname(vp), s)
            q = subprocess.run(["ffprobe","-v","error","-select_streams","a:0","-show_entries","stream=sample_rate","-of","csv=p=0",sp],capture_output=True,text=True)
            if q.stdout.strip(): rates.add(q.stdout.strip())
    checks["unique_segments"] = len(segs_all) == len(set(segs_all))
    checks["segments_start_with_keyframe"] = kf_ok
    checks["segment_grid_aligned"] = len(set(nseg)) == 1 and all(abs(x - 4.0) < 0.05 for d in durs for x in d[:-1])
    checks["audio_single_rate"] = len(rates) <= 1 and bool(rates)
lint = subprocess.run(["python3", LINT, fixed], capture_output=True, text=True)
checks["lint_errors_left"] = sum(1 for l in lint.stdout.splitlines() if "| ERROR |" in l)
checks["vbv_caps"] = "HLS-04" not in lint.stdout
res["checks"] = checks
passed = [k for k in ("ladder_monotonic","unique_segments","segments_start_with_keyframe","segment_grid_aligned","audio_single_rate","vbv_caps") if checks.get(k) is True]
res["output_checks_passed"] = len(passed) + (1 if res["exit_code"] == 0 else 0) + (1 if res["master_playlist"] else 0)
res["output_checks_total"] = 8
print(json.dumps(res))
