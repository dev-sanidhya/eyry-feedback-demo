"""Copies every saved line that the demo can say into lines/, which goes into the repository, so a server never has to make them again: .venv/bin/python bundle.py"""
import asyncio, hashlib, shutil
import numpy as np, live
from explain import MEANING
from voice import ROOT, LINES, find, key, speak


async def main():
    LINES.mkdir(exist_ok=True); want = {}
    for f in live.SCRIPTS:
        m = live.Mouth(None, f); L = live.Lines(f, {}).all() + (live.Lines(f, {}, True).all() if f == "partner" else []) + list(MEANING[f].values())
        for x in L:
            t = m._text(x); p = find(key("tts", t, *m.voice).with_suffix(".pcm"))
            if not p.exists(): continue
            want[p.name] = p; await m.clip(x)
            if (s := live.pace_of(t)) != 1:
                b = (np.clip(await speak(None, t, *m.voice), -1, 1) * 32767).astype("<i2").tobytes(); q = find(live.FAST / f"{hashlib.sha1(b).hexdigest()[:20]}-{s}.pcm"); want[q.name] = q
    for n, p in want.items():
        if p.parent != LINES: shutil.copy2(p, LINES / n)
    for q in LINES.glob("*.pcm"):
        if q.name not in want: q.unlink()
    print(len(want), "files,", round(sum(p.stat().st_size for p in LINES.glob("*.pcm")) / 1e6), "MB in lines/")

if __name__ == "__main__": asyncio.run(main())
