"""Runs both feedback calls and saves the recordings, the transcripts and the filled forms.
  ../moneystar-voice-clone/.venv/bin/python build.py
The test customer's line is spoken, put through a phone filter and transcribed. The agent works only from that text: it either fills the answer or asks again."""
import asyncio, json, random, subprocess, sys
import aiohttp, numpy as np
from voice import R, ROOT, hear, phone, speak, think
from calls import CALLS, SHEET

FORMS = json.loads((ROOT / "forms.json").read_text())
SAY_AS = {"en-IN": "Airy", "hi-IN": "एरी"}          # how the voice says Eyry. To be confirmed with Mohit

SYSTEM = """You fill in one question of a feedback form from what a person said on a phone call. Use only their words. Never guess.
Reply with JSON only: {"status": "answered" | "unclear" | "question", "value": ..., "topic": ...}
- status "question": they asked something instead of answering. topic is "confidential" (will someone be told, who sees it), "length" (how long will this take) or "other".
- status "unclear": the reply does not clearly settle the answer.
- status "answered": value holds the answer.
If they correct themselves, use the last thing they said.
Kind "rating": value is a whole number 1 to 5, only if they said a number. Words such as good, okay, decent or theek without a number are "unclear".
Kind "choice": value is the NUMBER of the one option that fits. If two options fit equally, "unclear".
Kind "text": value is their answer as a short, faithful note in the same language and Roman letters, in the words they used. Add nothing.
Kind "confirm": value is true for yes, false for no."""


def pair(line): return line if isinstance(line, tuple) else (line, line)


async def read(http, kind, title, options, asked, heard):
    o = "\n".join(f"{i + 1}. {x}" for i, x in enumerate(options))
    d = await think(http, SYSTEM, f"Kind: {kind}\nForm question: {title}\n{'Options:' + chr(10) + o + chr(10) if o else ''}The agent asked: {asked}\nThe person said: {heard}")
    s, v = d.get("status"), d.get("value")
    if s == "question": return "question", d.get("topic") if d.get("topic") in ("confidential", "length") else "other"
    if s != "answered": return "unclear", None
    if kind == "rating": return ("answered", int(v)) if str(v) in "12345" and len(str(v)) == 1 else ("unclear", None)          # the code decides what may enter the form
    if kind == "choice": return ("answered", options[int(v) - 1]) if str(v).isdigit() and 1 <= int(v) <= len(options) else ("unclear", None)
    if kind == "confirm": return ("answered", v) if isinstance(v, bool) else ("unclear", None)
    return ("answered", str(v).strip()) if str(v or "").strip() else ("unclear", None)


async def call(http, name):
    c, form, rnd = CALLS[name], {q["n"]: q for q in FORMS[name]["questions"]}, random.Random(7)
    track, events, answers, t = [], [], {}, .6
    (av, al, ap), (cv, cl, cp) = c["agent"], c["customer"]

    async def say(line, q=None):
        nonlocal t
        spoken, shown = pair(line); x = await speak(http, spoken.replace("Eyry", SAY_AS[al]), av, al, ap)
        x = x * (.09 / max(1e-6, np.sqrt((x[np.abs(x) > .02] ** 2).mean()))); track.append((t, x)); events.append(dict(who="agent", start=round(t, 2), end=round(t + len(x) / R, 2), text=shown, q=q)); t += len(x) / R

    async def reply(text, q=None):
        nonlocal t
        t += rnd.uniform(.5, .95); x = phone(await speak(http, text, cv, cl, cp)); heard = await hear(http, x, cl, "translit")
        x = x * (.085 / max(1e-6, np.sqrt((x[np.abs(x) > .02] ** 2).mean()))); track.append((t, x)); events.append(dict(who="customer", start=round(t, 2), end=round(t + len(x) / R, 2), text=heard, q=q)); t += len(x) / R; end = t; t += rnd.uniform(.85, 1.2)
        return heard, end

    for i, (line, said) in enumerate(c["open"]):
        await say(line); heard, end = await reply(said[0]); s, v = await read(http, "confirm", "Is this right?", [], pair(line)[1], heard)
        if (s, v) != ("answered", True): raise SystemExit(f"{name}: opening {i + 1} was not confirmed: {heard!r}")
    for n, v in SHEET[name].items(): answers[n] = dict(value=v, at=round(end + .3, 2), source="sheet", tries=0)      # confirmed by the customer in one go

    ack, k = None, 0
    for n, ask, again, said, _ in c["ask"]:
        q, line = form[n], pair(ask)
        for attempt, words in enumerate(said):
            full = tuple(f"{a} {b}" for a, b in zip(pair(ack), line)) if ack else line; await say(full, n); heard, end = await reply(words, n)
            s, v = await read(http, q["kind"], q["title"], q["options"], line[1], heard)
            if s == "answered": break
            ack, line = (c["faq"][v] if s == "question" else None), pair(again)
            print(f"  {name} {n}: {s}, asking again. Heard: {heard}")
        else: print(f"  FAILED {name} {n}: no usable answer. Last heard: {heard!r}"); ack = None; continue
        if attempt + 1 < len(said): print(f"  NOTE {name} {n}: second reply not needed")
        answers[n] = dict(value=v, at=round(end + .3, 2), source="call", tries=attempt + 1, heard=heard, flag=v in c["flags"].get(n, []))
        ack = c["ack_for"].get((n, v)) or c["ack_for"].get((n, "*"))
        if not ack and q["kind"] == "rating" and v <= 2: ack = c["sorry"]
        if not ack and q["kind"] != "rating": ack = c["acks"][k % len(c["acks"])]; k += 1
    if ack: pass          # the goodbye already thanks them
    await say(c["close"]); await reply(c["bye"]); total = t

    y = np.zeros(int((total + .5) * R)); [y.__setitem__(slice(int(a * R), int(a * R) + len(x)), y[int(a * R): int(a * R) + len(x)] + x) for a, x in track]
    y += np.random.default_rng(1).normal(0, .0007, len(y)); y *= min(1, .95 / np.abs(y).max())
    out = ROOT / "recordings" / f"{name}-call.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(R), "-ac", "1", "-i", "-", "-b:a", "96k", str(out)], input=(y * 32767).astype("<i2").tobytes(), check=True)
    w = len(y) // 400; peaks = [round(float(np.abs(y[i * w:(i + 1) * w]).max()), 2) for i in range(400)]
    print(f"{name}: {len(answers)} of {len(form)} questions filled, {int(len(y) / R // 60)}:{int(len(y) / R % 60):02d}")
    return dict(length=round(len(y) / R, 2), names=c["names"], events=events, answers=answers, peaks=peaks)


async def prepare(http):
    """Every line that is known in advance is spoken and transcribed side by side, four at a time. All of it is saved, so call() finds it ready"""
    sem = asyncio.Semaphore(4)
    async def agent(c, line):
        v, l, p = c["agent"]
        async with sem: await speak(http, pair(line)[0].replace("Eyry", SAY_AS[l]), v, l, p)
    async def customer(c, line):
        v, l, p = c["customer"]
        async with sem: await hear(http, phone(await speak(http, line, v, l, p)), l, "translit")
    jobs = []
    for c in CALLS.values():
        jobs += [agent(c, a) for a, _ in c["open"]] + [agent(c, c["close"])]
        jobs += [customer(c, x) for _, said in c["open"] for x in said] + [customer(c, x) for q in c["ask"] for x in q[3]] + [customer(c, c["bye"])]
    await asyncio.gather(*jobs)


async def main():
    async with aiohttp.ClientSession() as http:
        await prepare(http); res = dict(zip(CALLS, await asyncio.gather(*(call(http, n) for n in CALLS))))
    (ROOT / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))

if __name__ == "__main__": asyncio.run(main())
