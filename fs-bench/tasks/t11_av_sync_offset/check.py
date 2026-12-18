import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import main, eq, close

def cases(f):
    a_sr = {"ntp": 1000.0, "rtp": 48000, "clock": 48000}
    v_sr = {"ntp": 1000.0, "rtp": 90000, "clock": 90000}
    close(f(48000 + 4800, a_sr, 90000 + 9000, v_sr), 0.0, 0.05, "in sync")
    close(f(48000 + 4800 + 480, a_sr, 90000 + 9000, v_sr), 10.0, 0.05, "audio 10 ms later")
    close(f(48000, a_sr, 90000 + 4500, v_sr), -50.0, 0.05, "video 50 ms later")
    # wraparound: SR rtp near 2**32, frame timestamp after the wrap
    a2 = {"ntp": 5000.25, "rtp": 4294967000, "clock": 48000}
    v2 = {"ntp": 5000.0, "rtp": 4294960000, "clock": 90000}
    close(f((4294967000 + 960) % 2**32, a2, (4294960000 + 24300) % 2**32, v2), 0.0, 0.05, "both wrap")
    close(f(4294967000 - 480, a2, 4294960000 + 22500, v2), -10.0, 0.05, "frame before SR")


main("av_offset_ms", cases)
