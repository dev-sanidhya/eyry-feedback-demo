"""Replies that are not in the calls, to see if the answers are still read right. Also: does speech recognition hear the agent's lines as written?"""
import asyncio, difflib, re, aiohttp
from build import FORMS, SAY_AS, pair, read
from calls import CALLS
from voice import hear, speak
T = [("client", 10, "No, honestly she was not what I wanted at all.", "Not satisfied"), ("client", 10, "It was fine.", None), ("client", 11, "Ten out of ten!", None), ("client", 11, "Three and a half.", None), ("client", 11, "Two. Actually no, three.", 3),
     ("client", 12, "Yes, everything matched.", "Completely"), ("client", 13, "You sent someone the very same day.", "Same day"), ("client", 13, "It took almost a month.", "More than 15 days"), ("client", 16, "Terrible, she never picked up.", "Poor support"), ("client", 19, "Not once.", "Never"),
     ("client", 20, "I'm not sure.", "Maybe"), ("client", 28, "Of course I would.", "Definitely"), ("client", 28, "Why are you asking?", "?"), ("client", 29, "Not really, no.", "No"), ("client", 30, "Your prices were not clear.", "Pricing transparency"),
     ("client", 22, "Hmm, what do you mean?", "?"), ("client", 27, "One. Very bad.", 1), ("partner", 9, "Bahut badhiya tha.", None), ("partner", 9, "Do.", 2), ("partner", 11, "Khana bekaar tha, ek.", 1),
     ("partner", 13, "Nahi, bilkul nahi mila.", "Nahi mila"), ("partner", 14, "Thoda bahut seekha.", "Haan thoda bahut"), ("partner", 15, "Bachchon ko sambhalna.", "Bachcho ki care ki training"), ("partner", 18, "Bilkul alag kaam diya, match hi nahi hua.", "Bilkul match nahi hui"), ("partner", 21, "Phone hi nahi uthati thi.", "Bilkul support nahi mila"),
     ("partner", 27, "Haan bahut zyada kaam hai.", "Bahut zyada"), ("partner", 28, "Nahi, do mahine se salary nahi mili.", "Nahi"), ("partner", 29, "Nahi didi, mujhe dar lagta hai.", "Safe nahi feel hota"), ("partner", 29, "Kabhi kabhi dar lagta hai.", "Kabhi-kabhi unsafe feel hota hai"), ("partner", 32, "Pata nahi, dekhenge.", "Shayad")]
async def main():
    sem, sem2 = asyncio.Semaphore(6), asyncio.Semaphore(6)
    async with aiohttp.ClientSession() as http:
        async def one(k, n, said, want):
            q = FORMS[k]["questions"][n - 1]; ask = next(pair(a)[1] for m, a, *_ in CALLS[k]["ask"] if m == n)
            async with sem: s, v = await read(http, q["kind"], q["title"], q["options"], ask, said)
            got = "?" if s == "question" else v; ok = got == want; print("" if ok else f"DIFFERENT {k} {n}: {said!r} got {got!r}, wanted {want!r}\n", end=""); return ok
        async def voice(k, line):
            c = CALLS[k]; v, l, p = c["agent"]; spoken, shown = pair(line)
            async with sem2: heard = await hear(http, await speak(http, spoken.replace("Eyry", SAY_AS[l]), v, l, p), l, "translit")
            n = lambda s: re.sub(r"[^a-z ]", "", s.lower()); return difflib.SequenceMatcher(None, n(shown), n(heard)).ratio(), shown, heard
        lines = [(k, a) for k, c in CALLS.items() for a in [x[0] for x in c["open"]] + [x[1] for x in c["ask"]] + [c["close"]]]
        oks, vs = await asyncio.gather(asyncio.gather(*(one(*t) for t in T)), asyncio.gather(*(voice(*x) for x in lines)))
    print(f"New replies read right: {sum(oks)}/{len(T)}"); print("Agent lines heard least like the text:")
    for r, s, h in sorted(vs)[:9]: print(f"  {r:.2f} {s}\n       {h}")
    print("Eyry was heard as:", [m for _, s, h in vs if "Eyry" in s for m in re.findall(r"\b(?:[Aa]i?e?r[iy]e?|[EeÉA]+[iy]?r[iy]+|\w*airy|[Ee]ri)\b", h)])
asyncio.run(main())
