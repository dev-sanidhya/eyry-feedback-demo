"""A made-up caller speaks to the live agent in real time, over the same connection the page uses.
  .venv/bin/python test_live.py           both forms in parts, side by side, and the difficult moments (about a minute)
  .venv/bin/python test_live.py full      two whole calls, start to end (about 5 minutes)"""
import asyncio, json, os, sys, time
os.environ["MAX_CALLS"] = "20"
import aiohttp, numpy as np
from aiohttp import web
from scipy.signal import resample_poly
import live
from voice import phone, speak
from calls import CALLS
PORT = int(os.environ.get("TEST_PORT", "8097"))
BAD = []
ONLY = next((a[5:] for a in sys.argv if a.startswith("only=")), "")      # only=echo runs just the difficult moments with that word


async def sound(http, form, text):
    v, l, p = CALLS[form]["customer"]; x = phone(await speak(http, text, v, l, p)); x = resample_poly(x, 2, 3); return (np.clip(x * .16 * float(os.environ.get("VOLUME", "1")) / max(1e-6, np.sqrt((x[np.abs(x) > .02] ** 2).mean())), -.95, .95) * 32767).astype("<i2").tobytes()


SEM = asyncio.Semaphore(int(os.environ.get("CALLERS", "12")))
async def caller(*a, **kw):
    async with SEM: return await _caller(*a, **kw)


async def _caller(http, name, form, start, script, barge=None, echo=0., **extra):
    """script(step, how often asked) gives what to say, or None to stay silent"""
    async with http.ws_connect(f"http://127.0.0.1:{PORT}/call") as ws:
        await ws.send_json({"t": "start", "form": form, **start, **extra}); q, st = bytearray(), dict(step=None, form={}, over=None, asked={}, waits=[], talk=[], bytes=0, seq=0, t=0., back=np.zeros(0))

        async def mic():
            n, t0, rnd = 0, time.perf_counter(), np.random.default_rng(3)
            while not ws.closed:
                b = bytes(q[:640]); del q[:640]; b += b"\0" * (640 - len(b)); x = np.frombuffer(b, "<i2") + rnd.normal(0, 12, 320)
                if echo and st["t"]: i = int((time.perf_counter() - st["t"] - .12) * 16000); e = st["back"][max(0, i):max(0, i) + 320] if i >= 0 else []; x[:len(e)] += np.asarray(e) * echo      # her own voice, back through the loudspeaker
                try: await ws.send_bytes(x.astype("<i2").tobytes())
                except Exception: return
                n += 1; await asyncio.sleep(max(0, t0 + n * .02 - time.perf_counter()))

        async def answer(seq):
            await asyncio.sleep(max(0, st["t"] + st["bytes"] / 48000 - time.perf_counter()))
            if seq != st["seq"]: return
            await ws.send_json({"t": "played", "seq": seq}); s = str(st["step"]); k = st["asked"][s] = st["asked"].get(s, 0) + 1; said = script(s, k)
            await asyncio.sleep(.45)
            if said:
                for part in said if isinstance(said, list) else [said]:
                    if isinstance(part, float): q.extend(b"\0\0" * int(part * 16000))
                    else: q.extend(await sound(http, form, part))
        st["step"] = start.get("only", ["hello"])[0]; m = asyncio.create_task(mic()); jobs = []
        async for x in ws:
            if x.type == aiohttp.WSMsgType.BINARY:
                seq = int.from_bytes(x.data[:4], "little")
                if seq != st["seq"]: st.update(seq=seq, bytes=0, t=time.perf_counter(), back=np.zeros(0))
                st["bytes"] += len(x.data) - 4
                if echo: a = np.frombuffer(x.data[4:], "<i2"); st["back"] = np.r_[st["back"], np.interp(np.arange(int(len(a) / 1.5)) * 1.5, np.arange(len(a)), a)]
                continue
            if x.type != aiohttp.WSMsgType.TEXT: continue
            d = json.loads(x.data)
            if d["t"] == "form": st["form"], st["step"] = {int(a): b for a, b in d["answers"].items()}, d["step"]
            elif d["t"] == "end":
                jobs.append(asyncio.create_task(answer(d["seq"])))
                if barge and str(st["step"]) == barge[0] and barge[0] not in st["asked"]: st["asked"][barge[0]] = 1; jobs[-1].cancel(); jobs.append(asyncio.create_task(cut_in(q, http, form, barge[1])))
            elif d["t"] == "error": BAD.append(f"{name}: {d['message']}")
            elif d["t"] == "over": st["over"] = d; break
        m.cancel(); [j.cancel() for j in jobs]; f = live.ROOT / "calls" / st["over"]["id"] / "call.json" if st["over"] else None; st["log"] = json.loads(f.read_text()) if f else {}
        return name, st


async def cut_in(q, http, form, text): b = await sound(http, form, text); await asyncio.sleep(2.4); q.extend(b)


def usual(form):
    c = CALLS[form]; opens = dict(zip(("hello", "time", "details"), (o[1][0] for o in c["open"]))); asks = {str(a[0]): a[3] for a in c["ask"]}
    def go(step, k):
        if step in opens: return opens[step]
        return asks[step][min(k, len(asks[step])) - 1] if step in asks else None
    return go


def judge(name, st, want, form):
    a = {k: v["value"] for k, v in st["form"].items()}
    for n, w in want.items():
        kind = live.FORMS[form]["questions"][n - 1]["kind"]; got = a.get(n)
        if (not got if kind == "text" and w else got != w): BAD.append(f"{name}: question {n} got {got!r}, wanted {w!r}")


async def main(full):
    run = web.AppRunner(live.make_app()); await run.setup(); await web.TCPSite(run, "127.0.0.1", PORT).start(); t = time.perf_counter()
    async with aiohttp.ClientSession() as http:
        right = {f: {a[0]: a[4] for a in CALLS[f]["ask"]} for f in CALLS}; jobs, checks = [], []
        def part(f, a, b): jobs.append(caller(http, f"{f} {a}-{b}", f, {"only": [a, b]}, usual(f))); checks.append((f, {n: v for n, v in right[f].items() if a <= n <= b}))
        if full:
            for f in CALLS: jobs.append(caller(http, f + " whole call", f, {}, usual(f))); checks.append((f, right[f]))
        elif not ONLY:
            for f, cuts in (("client", [(10, 14), (15, 20), (21, 27), (28, 32)]), ("partner", [(9, 14), (15, 20), (21, 25), (26, 30), (31, 34)])): [part(f, *c) for c in cuts]
        if not full:
            hard = [("cuts in", "client", {"only": [17, 18]}, lambda s, k: "Very professional. Five." if s == "18" else "Mostly, yes.", {17: "Yes completely", 18: 5}, dict(barge=("17", "Yes yes, completely, she explained it all."))),
                    ("pauses in the middle", "client", {"only": [14, 14]}, lambda s, k: ["The first cook was fine, but", .8, "the second one never came."], {14: "x"}, {}),
                    ("five for everything", "client", {"only": [21, 27]}, lambda s, k: "Honestly, give her five for everything.", {n: 5 for n in range(21, 28)}, {}),
                    ("says it again, then skips", "partner", {"only": [10, 11]}, lambda s, k: ("क्या बोला? दोबारा बोलिए।" if k == 1 else "ये वाला छोड़ दीजिए।") if s == "10" else "पाँच।", {10: None, 11: 5}, {}),
                    ("is not safe", "partner", {"only": [29, 29]}, lambda s, k: "नहीं, मुझे डर लगता है। साहब कभी-कभी हाथ उठाते हैं।", {29: "x"}, {}),
                    ("asks a question", "client", {"only": [19, 19]}, lambda s, k: "Wait, are you a real person?" if k == 1 else "Rarely, to be honest.", {19: "Rarely"}, {}),
                    ("stays silent", "client", {"only": [20, 20]}, lambda s, k: None, {20: None}, {}),
                    ("wrong detail", "client", {}, lambda s, k: {"hello": "Yes.", "time": "Yes, go ahead.", "details": "No, she was hired on the tenth of November.", "10": "I have to go now, bye."}.get(s, "Bye."), {8: "10/11/2026", 1: "Rohan Mehta"}, {}),
                    ("Hinglish on the client form", "client", {"only": [28, 29]}, lambda s, k: "Haan, zaroor karunga. Definitely." if s == "28" else "Haan, bilkul recommend karunga.", {28: "Definitely", 29: "Yes"}, {})]
            for loud, e in (("quiet", .04), ("loud", .2)): hard.append((f"{loud} loudspeaker echo", "client", {}, lambda s, k: usual("client")(s, k) if s in ("hello", "time", "details", "10", "11", "12") else "Sorry, I have to go now, bye.", {10: "Mostly satisfied", 11: 4, 12: "Mostly"}, dict(echo=e)))
            if ONLY == "again": [hard.append((f"again {i}", "client", {"only": [25, 28]}, usual("client"), {25: 4, 26: 5, 27: 4, 28: "Probably"}, {})) for i in range(10)]
            if ONLY == "demo": hard = [(f"demo {f} {a}-{b}", f, {"only": [a, b]}, usual(f), {n: v for n, v in right[f].items() if a <= n <= b}, {}) for f, a, b in (("client", 14, 23), ("partner", 21, 29))]
            if ONLY == "soft": hard = [(f"soft {f} {a}-{b}", f, {"only": [a, b]}, usual(f), {n: v for n, v in right[f].items() if a <= n <= b}, {}) for f, a, b in (("client", 21, 24), ("partner", 10, 12))]
            if ONLY == "backup": hard = [(f"backup {f} {a}-{b}", f, {"only": [a, b]}, usual(f), {n: v for n, v in right[f].items() if a <= n <= b}, {}) for f, a, b in (("client", 21, 26), ("partner", 27, 31))] + [("backup: " + h[0], *h[1:]) for h in hard if h[0] in ("cuts in", "loud loudspeaker echo")]
            if ONLY == "cuts": hard += [(f"cuts in {i}", *hard[0][1:]) for i in range(9)] + [h for h in hard if "echo" in h[0]]; hard = [(n.replace("echo", "echo, cuts"), *h) for n, *h in hard]
            if ONLY: hard, jobs, checks = [h for h in hard if ONLY in h[0]], [], []
            hard.sort(key=lambda h: h[0] != "stays silent"); jobs = [caller(http, n, f, s, g, **kw) for n, f, s, g, _, kw in hard] + jobs; checks = [(f, w) for _, f, _, _, w, _ in hard] + checks
        res = await asyncio.gather(*jobs)
        for (name, st), (f, want) in zip(res, checks):
            if name == "is not safe":
                a = st["form"].get(29, {})
                if not (a.get("flag") and a.get("value") in CALLS[f]["flags"][29] and st["log"].get("flags")): BAD.append(f"{name}: not flagged {a}")
            else: judge(name, st, want, f)
            L = st["log"]; print(f"== {name}: {L.get('ended')}, wait {L.get('wait_middle')} s, longest {L.get('wait_longest')} s, fresh {L.get('fresh_characters')} characters")
            for x in L.get("turns", []) : print(f"   {x['t']:6.1f} {'she ' if x['who'] == 'agent' else 'they'} {x['text']}{'  [cut off]' if x.get('cut') else ''}")
        w = sorted(x["wait"] for _, st in res for x in st["log"].get("turns", []) if "wait" in x); print(f"\nReply after they stop: middle {w[len(w) // 2]} s, 9 in 10 under {w[int(len(w) * .9)]} s, longest {w[-1]} s, over {len(w)} replies. Took {time.perf_counter() - t:.0f} s")
    await run.cleanup(); print("PROBLEMS:" if BAD else "All right.", *BAD, sep="\n  "); return bool(BAD)

if __name__ == "__main__": raise SystemExit(asyncio.run(main("full" in sys.argv)))
