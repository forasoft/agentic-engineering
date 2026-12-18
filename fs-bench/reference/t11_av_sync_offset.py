def _diff(ts, ref):
    d = (ts - ref) % 2 ** 32
    return d - 2 ** 32 if d >= 2 ** 31 else d


def av_offset_ms(audio_ts, audio_sr, video_ts, video_sr):
    a = audio_sr["ntp"] + _diff(audio_ts, audio_sr["rtp"]) / audio_sr["clock"]
    v = video_sr["ntp"] + _diff(video_ts, video_sr["rtp"]) / video_sr["clock"]
    return round((a - v) * 1000, 1)
