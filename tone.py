"""How sung a line sounds: its pitch, and how far the pitch swings (semitones). The model to follow is greeting number 2 of the MoneyStar agent, chosen by ear on 24 Dec"""
import wave
import numpy as np
from voice import R, ROOT
GOOD = ROOT.parent / "moneystar-voice-clone/recordings/greeting choices/2.wav"


def track(y):
    v = []
    for i in range(0, len(y) - 960, 240):
        f = y[i:i + 960] - y[i:i + 960].mean()
        if np.sqrt((f * f).mean()) > .02:
            c = np.correlate(f, f, "full")[959:]; k = R // 420 + int(c[R // 420:R // 110].argmax()); v += [12 * np.log2(R / k)] if c[k] > .5 * c[0] else []
    return np.array(v)


def tune(y) -> tuple[float, float]:
    v = track(y * (.1 / max(1e-6, np.sqrt((y[np.abs(y) > .02] ** 2).mean()) if (np.abs(y) > .02).any() else 1)))
    if len(v) < 8: return 0., 0.
    m = np.median(v); v = v[abs(v - m) < 11]; return float(2 ** (m / 12)), float(np.percentile(v, 90) - np.percentile(v, 10))


def load(p):
    with wave.open(str(p)) as w: x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768; r = w.getframerate()
    return x if r == R else np.interp(np.arange(int(len(x) * R / r)) * r / R, np.arange(len(x)), x)
