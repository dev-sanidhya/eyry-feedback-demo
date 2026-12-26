"""Listens to every saved line with Plivo Mayna (about Rs 2) and finds the ones with wrong or missing words.
  .venv/bin/python check_lines.py          only listens
  .venv/bin/python check_lines.py fix      also makes the bad and the most sung ones again, and keeps the better take (Inworld credit)"""
import asyncio, difflib, json, re, sys
import aiohttp, numpy as np
import flat, live
from persona import Lines
from tone import tune
from voice import ROOT, key, spent
from agent.accent import indian
SUNG = 9.0
DIGIT = dict(zip("12345", "एक दो तीन चार पाँच".split()))


def flatten(t):
    t = re.sub(r"[^\w\u0900-\u097F ]", " ", re.sub(r"\b(airy|airi|aerie|eri)\b", "एरी", t.lower())); t = re.sub(r"\b[1-5]\b", lambda m: DIGIT[m[0]], t)
    for a, b in zip("one two three four five".split(), DIGIT.values()): t = re.sub(rf"\b{a}\b", b, t)
    return re.sub(r"[़ँंः\s]", "", indian(t))
def alike(a, b): return difflib.SequenceMatcher(None, flatten(a), flatten(b), autojunk=False).ratio()


async def listen(http, sem, x):
    from scipy.signal import resample_poly
    pcm = (np.clip(np.r_[np.zeros(4000), resample_poly(x, 2, 3), np.zeros(6000)], -1, 1) * 32767).astype("<i2").tobytes()
    async with sem:
        for _ in range(3):
            try: return await asyncio.wait_for(live.mayna(http, pcm, None), 25)
            except Exception as e: err = e
    return f"(not checked: {err!r})"


async def main(fix):
    ears, mouth = asyncio.Semaphore(16), asyncio.Semaphore(4); book = ROOT / "cache" / "flat.json"; done = json.loads(book.read_text())
    async with aiohttp.ClientSession() as http:
        async def one(m, x):
            t = m._text(x); p = key("tts", t, *m.voice).with_suffix(".pcm"); y = np.frombuffer(p.read_bytes(), "<i2") / 32768; heard = await listen(http, ears, y); like, swing = alike(t, heard), tune(y)[1]; again = ""
            if fix and (like < .86 or flat.short(t) and swing > SUNG):
                async with mouth: z, sw, way = await flat.line(http, t, *m.voice)
                h = await listen(http, ears, z); l = alike(t, h)
                if (l >= .86 and (like < .86 or sw < swing)) or l > like + .05: p.write_bytes((np.clip(z, -1, 1) * 32767).astype("<i2").tobytes()); done[p.name] = dict(text=x[1], swing=round(sw, 1), flat=way); again = f"  (new take, was {like:.2f} and {swing:.1f})"; like, swing, heard = l, sw, h
            return like, swing, x[1], heard, again
        todo = {m._text(x): (m, x) for f in live.FORMS for m in [live.Mouth(http, f)] for x in Lines(f, {}).all() + (Lines(f, {}, True).all() if f == "partner" else [])}
        r = sorted(await asyncio.gather(*(one(*t) for t in todo.values())))
    book.write_text(json.dumps(done, ensure_ascii=False, indent=1)); bad = [x for x in r if x[0] < .86]
    print(len(r), "lines heard,", len(bad), "doubtful,", sum(bool(x[4]) for x in r), "made again. Swing in the middle", round(float(np.median([x[1] for x in r])), 1), "| Inworld used", spent())
    for x in r[:max(len(bad), 8)]: print(f"  {x[0]:.2f} {x[2]}{x[4]}\n       heard: {x[3]}")

if __name__ == "__main__": asyncio.run(main("fix" in sys.argv))
