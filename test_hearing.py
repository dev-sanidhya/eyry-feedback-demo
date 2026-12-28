"""Ratings that were said but not taken (28 Dec 2026: a client's "paanch" was met with silence). Free: nothing here reaches a paid service.
  .venv/bin/python test_hearing.py"""
import asyncio, json, unicodedata
import aiohttp, numpy as np
from aiohttp import web
import live
from plain import plain
from voice import LINES
BAD = []

SAID = {5: "5|5 star|5 star दूँगी|मैं 5 star rating दूंगी|फाइव|फ़ाइव स्टार देना है|मैं फाइव स्टार दूँगी|फाइव दे दो|पांच स्टार|पाँच में से पाँच|5 में से 5|5 out of 5|5/5|5-star|५ स्टार|फाइव आउट ऑफ फाइव|पांचों स्टार|पूरे 5 number|full 5 star|five five|हाँ, 5|बहुत अच्छा था, 5 star|I would like to give five star rating|मैं इनको फाइव स्टार रेटिंग देना चाहती हूं|मेरे को आवाज़ आ रही है 5 दूँगा एक से 5 में 5|अच्छा रहा 5|full marks|पूरे नंबर|paanch star dungi",
        4: "4|चार|फोर स्टार दूंगी|5 में से 4|4 out of 5|4/5|पाँच में से चार|chaar de do|एक से 5 में 4", 3: "3 star|थ्री स्टार रेटिंग|तीन दूँगी", 2: "दो|दो स्टार दूंगी|टू स्टार दूंगी|2 star|दो नंबर", 1: "वन स्टार|एक स्टार दूंगी|एक|one star दूँगी|बहुत खराब, एक"}
NOT = "अच्छा था|But|आज|4.5|साढ़े चार|चार या पाँच|5 नहीं 4|एक मिनट|एक बात बताओ|one minute|दे दो|5 दिन लगे|पाँच नहीं दूँगी|पाँच में से|एक से पाँच में|कमरे में 4 लोग थे|not 5|6 star|10|जल्दी मिल गई थी एक से 5 दिन के अंदर|पूरे नंबर नहीं दूँगी|<script>alert(1)</script>"


def phrases():
    q = dict(n=16, kind="rating", options=[])
    def read(x): x = unicodedata.normalize("NFC", x); return (plain("partner", 16, q, x, 0, live.NUMBERS) or live.quick("rating", q, x) or {}).get("value")
    for want, x in [(v, x) for v, s in SAID.items() for x in s.split("|")] + [(None, x) for x in NOT.split("|")]:
        if (got := read(x)) != want: BAD.append(f"'{x}' was read as {got}, wanted {want}")


def after_quiet():
    """A short word after a long quiet must be noticed as surely as after a short one"""
    words = []
    for p in sorted(LINES.glob("*.pcm"), key=lambda p: p.stat().st_size)[:14]:          # the first syllable or two of her shortest lines
        x = np.frombuffer(p.read_bytes(), "<i2").astype(float); a = np.flatnonzero(np.abs(x) > 600)[0]; x = x[a:a + int(24000 * .34)]; words.append(np.interp(np.arange(int(len(x) / 1.5)) * 1.5, np.arange(len(x)), x))
    def sure(w, quiet):          # how sure the detector is, on average, while the word lasts
        v, n = live.Voiced().speech, int(quiet * 16000) // 512 * 512; x = np.r_[np.zeros(n), w * .6, np.zeros(1600)].round(); p = [v(x[k:k + 512]) for k in range(0, len(x) - 512, 512)]; return float(np.mean(p[n // 512:]))
    short, long = np.mean([sure(w, 1) for w in words]), np.mean([sure(w, 30) for w in words])
    if long < .93 * short: BAD.append(f"the voice detector goes numb: {short:.2f} sure after 1 s of quiet, {long:.2f} after 30 s")
    print(f"voice detector: {short:.2f} sure after 1 s of quiet, {long:.2f} after 30 s")


async def lost_reply():
    """Mayna never answers the second Finalize. Only that answer may need the backups, not every one after it"""
    count = [0]
    async def fake(req):
        ws = web.WebSocketResponse(); await ws.prepare(req); word = None
        async for m in ws:
            if m.type == aiohttp.WSMsgType.BINARY:
                if (x := np.frombuffer(m.data, "<i2")).any(): word = int(x.max())
            elif m.type == aiohttp.WSMsgType.TEXT and "Finalize" in m.data:
                count[0] += 1
                if count[0] != 2: await ws.send_json(dict(type="Results", is_final=True, from_finalize=True, channel=dict(alternatives=[dict(transcript=f"word {word}")])))
        return ws
    app = web.Application(); app.router.add_get("/{x:.*}", fake); run = web.AppRunner(app); await run.setup(); site = web.TCPSite(run, "127.0.0.1", 0); await site.start(); port = site._server.sockets[0].getsockname()[1]
    live.C.PLIVO_WS, live.C.PLIVO_TOKEN = f"ws://127.0.0.1:{port}", "test"; got = []
    async with aiohttp.ClientSession() as http:
        line = live.Line(http); await asyncio.sleep(.3)
        for i in range(1, 7):
            line.open(i * 1000); line.audio(np.full(1600, i, "<i2").tobytes()); line.stop(); got.append(await line.text(i * 1000, .8)); await asyncio.sleep(.3)
        line.close()
    await run.cleanup()
    if got != ["word 1", None, "word 3", "word 4", "word 5", "word 6"]: BAD.append(f"one lost reply: {got}")


if __name__ == "__main__":
    phrases(); after_quiet(); asyncio.run(lost_reply()); print("PROBLEMS:" if BAD else "All right.", *BAD, sep="\n  "); raise SystemExit(bool(BAD))
