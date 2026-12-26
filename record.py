"""Speaks saved lines with their natural ending: no commas (so the tone stays flat) but a full stop, and nothing is cut off.
New takes wait in cache/new until they are checked. The spending counter is updated under a lock."""
import asyncio, re
import numpy as np
from flat import plain, say, short
from voice import ROOT, key
NEW = ROOT / "cache" / "new"


def text_for(t):
    """A short line: no pauses inside, a full stop at the end. A long one, or a list of choices, keeps its commas"""
    end = "।" if re.search(r"[\u0900-\u097F]", t) else "."
    return plain(t) + end if short(t) else t.replace("!", end)


async def record(http, sem, t, voice):
    p = NEW / key("tts", t, *voice).with_suffix(".pcm").name
    if p.exists(): return p
    async with sem:
        for n in range(3):
            try: x = await say(http, text_for(t), *voice); break
            except RuntimeError as e:
                if n == 2 or not re.search(r"Voice (429|5\d\d)", str(e)): raise
                await asyncio.sleep(1 + 2 * n)
    NEW.mkdir(exist_ok=True); p.write_bytes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()); return p
