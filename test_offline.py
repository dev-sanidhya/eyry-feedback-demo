"""Difficult callers and outages, on all four versions. Nothing here reaches Groq, Gemini, Inworld, Plivo or Sarvam: the model, the voice service and the ears are stand-ins.
  .venv/bin/python test_offline.py"""
import asyncio, json, logging, random, sys, time
import aiohttp
from aiohttp import web
import live, voice
PORT, BAD, FRESH = int(__import__("os").environ.get("TEST_PORT", "8097")), [], []
ONLY = sys.argv[1] if len(sys.argv) > 1 else ""          # only the calls with these words in their name
live.HOLD_S = live.HOLD_ONE_S = live.HOLD_MORE_S = .3; live.MAX_CALLS = 200; live.QUIET_S = 1.
MODE = {}


def no_voice(text, *a, **k): FRESH.append(text); raise RuntimeError("Voice: test, no credit")
voice.request = live.request = no_voice; voice.spend = live.spend = lambda t: None


class NoLine:
    def __init__(self, http): pass
    def open(self, s): pass
    audio = open
    def stop(self): pass
    close = stop
    async def text(self, b, w=2.): return None
live.Line = NoLine


async def think(http, system, user):
    kind = "garbage" if "GARBAGE" in user else "wild" if "WILD" in user else "down"
    if kind == "down": raise RuntimeError("test: every model is down")
    if kind == "garbage": return random.choice([dict(status="answered", value=[1, 2], also="x", line=5, say=None), dict(status="answered", value=99, also=[{"n": "a"}, 3, {"n": 500, "value": 4}]), dict(status="answered", value=True), dict(status="unclear", say={"a": 1}, show=[])]), "test"
    return dict(status="stop", value=5, line="rude", also=[{"n": n, "value": 5} for n in range(1, 35)], say="We promise a refund of 500?", show="x", harm="yes"), "test"
live.think = think


async def call(http, name, form, lang, say, sheet=None, who="woman", only=None, most=260, wait=None):
    """say(step, times asked, line) gives the caller's words, None for silence, "HANGUP" to vanish"""
    out, asked, end, t0 = [], {}, None, time.time(); answers, passed, step = {}, [], only[0] if only else "hello"; cid = None
    async with http.ws_connect(f"http://127.0.0.1:{PORT}/call") as ws:
        await ws.send_json({"t": "start", "form": form, "lang": lang, "sheet": sheet or {}, "who": who, **({"only": only} if only else {})}); last = ""
        while True:
            if time.time() - t0 > 50: BAD.append(f"{name}: still going after 50 s and {len(out)} lines, at {step}. Last: {out[-3:]}"); break
            try: m = await ws.receive(timeout=12)
            except asyncio.TimeoutError: BAD.append(f"{name}: she went silent for 12 s after '{last[:60]}'"); break
            if m.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.ERROR): break
            if m.type != aiohttp.WSMsgType.TEXT: continue
            d = json.loads(m.data)
            if d["t"] == "ready": cid = d["id"]
            elif d["t"] == "form": answers, passed, step = {int(k): v for k, v in d["answers"].items()}, d["passed"], d["step"]
            elif d["t"] == "agent": last = d["text"]
            elif d["t"] == "error": BAD.append(f"{name}: page shows an error: {d['message']}")
            elif d["t"] == "end":
                out.append(last); await ws.send_json({"t": "played", "seq": d["seq"]})
                if len(out) > most: BAD.append(f"{name}: never ends, {most} lines, stuck at {step}"); break
                k = asked[step] = asked.get(step, 0) + 1; x = say(step, k, last)
                if x == "HANGUP": await ws.close(); break
                for y in x if isinstance(x, list) else [x] if x else []: await ws.send_json({"t": "typed", "text": y})
            elif d["t"] == "over": end = d; break
    return dict(name=name, out=out, answers=answers, passed=passed, end=end, id=cid, s=round(time.time() - t0, 1), form=form)


OPEN = lambda f: (lambda step, k, last: "yes" if step in ("hello", "time", "details") else f(step, k, last))
def number_ok(r):
    """Every value in the form must be one that the form allows"""
    for n, a in r["answers"].items():
        q = live.FORMS[r["form"]]["questions"][n - 1]; v = a["value"]
        if a["source"] == "sheet": continue
        if q["kind"] == "rating" and v not in (1, 2, 3, 4, 5) or q["kind"] == "choice" and v not in q["options"]: BAD.append(f"{r['name']}: question {n} holds {v!r}")


async def main():
    run = web.AppRunner(live.make_app()); await run.setup(); await web.TCPSite(run, "127.0.0.1", PORT).start(); ids = []
    V = [("client", "en"), ("client", "hi"), ("partner", "hi"), ("partner", "en")]; NEW = {"client": {1: "Zubin Irani", 3: "Noida", 4: "Cleaner", 5: "Part-time Domestic help", 6: "Farida Khan", 8: "31/12/2025", 9: "Arjun"}, "partner": {1: "Salma Bano", 3: "Patna, Bihar", 4: "Neeraj Gupta", 6: "Cooking", 7: "01/01/2026", 8: "Rohit"}}
    async with aiohttp.ClientSession() as http:
        jobs = []
        def add(name, f, l, say, check=lambda r: None, **kw): (not ONLY or ONLY in name) and jobs.append((name, check, call(http, name, f, l, say, **kw)))
        def finished(r, asked=True):
            if not r["end"] or r["end"]["why"] != "finished": BAD.append(f"{r['name']}: ended as {r['end'] and r['end']['why']}, wanted finished")
        for f, l in V:
            n = f"{f} {l}"; last = 32 if f == "client" else 34; first = 10 if f == "client" else 9
            def nothing(r): finished(r); [BAD.append(f"{r['name']}: {k} was filled with {a['value']!r} from a mumble") for k, a in r["answers"].items() if a["source"] != "sheet" and live.FORMS[r["form"]]["questions"][k - 1]["kind"] != "text"]
            add(f"{n}: mumbles all the way", f, l, OPEN(lambda s, k, x: "blarg fnord"), nothing)
            add(f"{n}: says yes to everything", f, l, OPEN(lambda s, k, x: "yes"), finished)
            add(f"{n}: says no to everything", f, l, OPEN(lambda s, k, x: "no"), finished)
            add(f"{n}: five to everything", f, l, OPEN(lambda s, k, x: "5"), finished)
            add(f"{n}: only asks to repeat", f, l, OPEN(lambda s, k, x: "can you repeat that"), finished)
            add(f"{n}: never understands", f, l, OPEN(lambda s, k, x: "I don't understand"), finished)
            add(f"{n}: only asks questions", f, l, OPEN(lambda s, k, x: "why do you want to know?"), finished)
            add(f"{n}: skips everything", f, l, OPEN(lambda s, k, x: "skip"), finished)
            add(f"{n}: the model talks rubbish", f, l, OPEN(lambda s, k, x: "GARBAGE words here"), finished)
            add(f"{n}: the model wants to hang up and swear", f, l, OPEN(lambda s, k, x: "WILD words here"), finished)
            add(f"{n}: new names, no voice credit", f, l, lambda s, k, x: "yes" if s in ("hello", "time", "details") else "5", finished, sheet=NEW[f])
            add(f"{n}: says stop", f, l, OPEN(lambda s, k, x: "bye, I have to go now"), lambda r: r["end"] and "stopped" in r["end"]["why"] or BAD.append(f"{r['name']}: did not stop: {r['end']}"))
            add(f"{n}: wrong person", f, l, lambda s, k, x: "no", lambda r: r["end"] and r["end"]["why"] == "wrong person" or BAD.append(f"{r['name']}: {r['end']}"))
            add(f"{n}: busy", f, l, lambda s, k, x: "yes" if s == "hello" else "no", lambda r: r["end"] and "later" in r["end"]["why"] or BAD.append(f"{r['name']}: {r['end']}"))
            add(f"{n}: details never right", f, l, lambda s, k, x: "yes" if s in ("hello", "time") else "no" if s in ("details", "fix") else "bye", lambda r: r["end"] or BAD.append(f"{r['name']}: no end"))
            add(f"{n}: vanishes", f, l, OPEN(lambda s, k, x: "5" if k < 2 and s != first + 3 else "HANGUP"), lambda r: (live.ROOT / "calls" / r["id"] / "answers.xlsx").exists() or BAD.append(f"{r['name']}: what was said before was not saved"))
            add(f"{n}: silent", f, l, lambda s, k, x: None, lambda r: r["end"] and r["end"]["why"] == "no answer" or BAD.append(f"{r['name']}: {r['end']}"))
            add(f"{n}: types three times at once", f, l, OPEN(lambda s, k, x: ["4", "5", "3"]), finished, only=[first, first + 9])
            add(f"{n}: strange text", f, l, OPEN(lambda s, k, x: ["<script>alert(1)</script>", "😀😀", "=1+1", "x" * 5000, "...", "5"][k % 6]), finished, only=[first, last], sheet={1: "<b>Bob</b>", 6: "=1+1"})
        add("partner hi: a man, no voice credit", "partner", "hi", OPEN(lambda s, k, x: "4"), finished, who="man")
        add("partner hi: a man, new names", "partner", "hi", OPEN(lambda s, k, x: "4"), finished, who="man", sheet=NEW["partner"])
        add("client en: staff behaviour misheard", "client", "en", OPEN(lambda s, k, x: "stop behavior"), finished, only=[31, 32])
        add("client en: done at the last question", "client", "en", OPEN(lambda s, k, x: "No, thank you. I'm done here"), finished, only=[32, 32])
        t = time.time(); res = await asyncio.gather(*(c for *_, c in jobs))
        for (name, check, _), r in zip(jobs, res): check(r); number_ok(r); ids.append(r["id"])
    await run.cleanup(); print(len(jobs), "calls in", round(time.time() - t), "s. Fresh lines wanted from the voice service:", len(FRESH))
    json.dump(res, open(live.ROOT / "cache" / f"offline-{PORT}.json", "w"), ensure_ascii=False, default=str)
    import shutil
    for i in ids:
        if i and (d := live.ROOT / "calls" / i).is_dir(): shutil.rmtree(d)
    print("PROBLEMS:" if BAD else "All right.", *sorted(set(BAD)), sep="\n  "); return bool(BAD)

if __name__ == "__main__": logging.disable(logging.WARNING); raise SystemExit(asyncio.run(main()))
