"""Speaks a line the flat way Sanidhya chose (greeting number 2): no pauses, running straight into more words, and only the line itself is kept."""
import asyncio, base64, json, re
import aiohttp, numpy as np
from scipy.signal import resample_poly
from voice import C, R, request, spend
from tone import tune

ON = {"en": " and after that", "hi": " और उसके बाद"}          # what it runs into. Cut off afterwards


def plain(t: str) -> str: return re.sub(r"\s+", " ", re.sub(r"[,!?।.…]", " ", t)).strip()


async def words(http, x):
    """Every word with its time, from Plivo Mayna"""
    from urllib.parse import urlencode
    pcm = (np.r_[np.zeros(3200), resample_poly(x, 2, 3), np.zeros(4800)] * 32767).astype("<i2").tobytes(); out = []
    url = f"{C.PLIVO_WS}/{C.PLIVO_ID}/STT/Realtime/?" + urlencode({"model": "mayna-v1", "language": "multi", "mayna_languages": "hi,en", "encoding": "linear16", "sample_rate": 16000, "interim_results": "false"})
    async with http.ws_connect(url, headers={"Authorization": "Basic " + base64.b64encode(f"{C.PLIVO_ID}:{C.PLIVO_TOKEN}".encode()).decode()}) as ws:
        for i in range(0, len(pcm), 6400): await ws.send_bytes(pcm[i:i + 6400])
        await ws.send_str('{"type":"Finalize"}')
        while True:
            m = await ws.receive(timeout=10)
            if m.type != aiohttp.WSMsgType.TEXT: raise RuntimeError("Mayna closed the line")
            d = json.loads(m.data)
            if d.get("type") == "error": raise RuntimeError(str(d.get("code")))
            if d.get("type") == "Results" and d.get("is_final"):
                out += d["channel"]["alternatives"][0].get("words") or []
                if d.get("from_finalize"): await ws.send_str('{"type":"CloseStream"}'); return [(w.get("word", ""), w["start"] - .2, w["end"] - .2) for w in out]


async def say(http, text, voice, lang, pace):
    spend(text); url, how = request(text, voice, lang, pace)
    async with http.post(url, **how) as r:
        if r.status != 200: raise RuntimeError(f"Voice {r.status} {(await r.text())[:150]}")
        b = base64.b64decode((await r.json())["audioContent"]); b = b[44:] if b[:4] == b"RIFF" else b
    return np.frombuffer(b[:len(b) // 2 * 2], "<i2") / 32768


def cut(x, w, n):
    """Up to the quietest moment between word n and the one after it"""
    H = R // 100; lo = int(max(w[n - 1][1] + .12, w[n - 1][2] - .12) * 100); hi = max(lo + 3, int(w[n][1] * 100) + 6)
    e = [np.sqrt((x[j * H:(j + 3) * H] ** 2).mean()) for j in range(lo, hi)]; y = x[:(lo + int(np.argmin(e)) + 2) * H].copy(); f = int(.035 * R); y[-f:] *= np.linspace(1, 0, f); return y


def short(t: str) -> bool:
    """One sentence, not long, and not a list of choices: those need their pauses"""
    return len(re.findall(r"[.!?।](?=\s|$)", t.strip())) <= 1 and len(t.split()) <= 14 and t.count(",") < 2


async def line(http, text, voice, lang, pace, takes=1):
    """A line to be saved: (sound, swing, made flat?)"""
    if not short(text): x = await say(http, text.replace("!", "।" if re.search(r"[\u0900-\u097F]", text) else "."), voice, lang, pace); return x, tune(x)[1], False
    hi = bool(re.search(r"[\u0900-\u097F]", text)); on = ON["hi" if hi else "en"]; n = len(plain(text).split()); best = None
    for _ in range(takes):
        x = await say(http, plain(text) + on, voice, lang, pace); w = await words(http, x); at = [i for i, a in enumerate(w) if i > 0 and abs(i - n) <= 3 and a[0].strip(".,।?").lower() in ("और", "and", "एंड", "aur")]
        if not at: continue
        y = cut(x, w, min(at, key=lambda i: abs(i - n))); sw = tune(y)[1]
        if best is None or sw < best[1]: best = y, sw, True
    if best is None: x = await say(http, text.replace("!", "."), voice, lang, pace); return x, tune(x)[1], False
    return best
