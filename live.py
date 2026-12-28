"""The live demo: a person talks to the agent in the browser and the form fills itself.
  .venv/bin/python live.py            then open http://localhost:8090
  .venv/bin/python live.py prepare    speak and save every fixed line (about Rs 13 of Inworld credit, once)
Hearing: Plivo Mayna, on one line kept open for the whole call, with backups. Understanding: DeepSeek, with backups. Voice: Inworld. The code, not the model, decides what may enter the form and what is asked next."""
import asyncio, base64, copy, hashlib, hmac, io, json, logging, os, re, secrets, subprocess, sys, time, unicodedata, wave
from datetime import datetime
from urllib.parse import urlencode
import aiohttp, numpy as np
from aiohttp import web
from voice import C, R, ROOT, find, key, request, speak, spend, spent, LIMIT
from agent.ear import Ear, Speech
from bank import BANK
from persona import SECTIONS, Lines
from explain import MEANING
from plain import plain, rating, BYE, SKIP, SWEAR, SOUNDS, AGAIN, STAR
from make_page import book

log = logging.getLogger("eyry")
FORMS = json.loads((ROOT / "forms.json").read_text())
SCRIPTS = {"client": "client", "client_hi": "client", "partner": "partner", "partner_en": "partner"}          # what she says -> the form it fills
BY_LANG = {("client", "hi"): "client_hi", ("partner", "en"): "partner_en"}
SPEED = float(os.environ.get("SPEED", "1.2"))          # how much faster a long line is played than it was recorded. The pitch stays the same
SHORT = 11          # a line of up to this many words keeps its normal speed
def pace_of(text): return 1. if len(text.split()) <= SHORT else SPEED
FAST = ROOT / "cache" / "fast"
CLONE = ("clone:voice2", "hi-IN", .92)          # the cloned voice of the MoneyStar agent
VOICES = {"clone": {"client": CLONE, "partner": CLONE}, "stock": {"client": ("Anjali", "en-IN", 1.0), "partner": ("Meher", "hi-IN", 1.0)}}          # stock: Inworld's own voices. VOICE=stock live.py
CHOSEN = os.environ.get("VOICE", "clone"); VOICE = {**VOICES[CHOSEN], "client_hi": VOICES[CHOSEN]["partner"], "partner_en": VOICES[CHOSEN]["client"]}
NEW_REACTIONS = 3          # how many times in a call a reaction may be spoken fresh, when no saved one fits
SAY_AS = {"client": "Airy", "partner_en": "Airy", "partner": "एरी", "client_hi": "एरी"}
HOLD_S, HOLD_ONE_S, HOLD_MORE_S = .55, .8, 1.3          # silence before the agent answers: normally, and when they stopped on "um", "but", "matlab"
BACK_S, STOP_S = 2.0, .3              # how far back a turn starts, so no first word is lost; silence that ends it
GAP_S, QUIET_S, MAX_S = .22, 8.0, 720
MAX_CALLS = int(os.environ.get("MAX_CALLS", "8")); CODE = os.environ.get("DEMO_CODE", ""); PORT = int(os.environ.get("PORT", "8090"))
W = re.compile(r"[\w\u0900-\u0963\u0966-\u097F]+")          # words, Hindi vowel signs included
MORE = set("मतलब लेकिन और तो कि क्योंकि पर वो um umm uh and but because so the a to i is was my of or like matlab lekin aur toh ki kyunki par woh wo jo hmm".split())
NODS = set("हाँ हां हांजी हाँजी जी हम्म ओके अच्छा ठीक है haan ha han ji hmm hm mm okay ok yes yeah yep right achha accha acha theek thik hai sure".split())
PROMISE = re.compile(r"\b(will|we'll|i'll|promise|guarantee|refund|definitely|karenge|karungi|doongi|denge)\b|करेंगे|करूँगी|दूँगी|देंगे|दिला|पक्का", re.I)

SYSTEM = """You are the listener on a phone feedback call for Eyry, a company that places domestic staff in homes. You are an AI assistant with a warm, calm, natural manner. You read what the person said, fill the form, and give a short human reaction. Reply with JSON only:
{"status": "...", "value": ..., "also": [{"n": question number, "value": ...}], "line": "", "say": "", "show": "", "harm": false}

status is one of:
- "answered": they answered the current question.
- "unclear": they spoke, but it does not settle the answer.
- "explain": they do not understand the question or a word in it, ask what you mean, what the choices are, or for an example.
- "question": they asked you something else instead of answering.
- "repeat": they only did not hear you, or want it said again.
- "skip": they do not want to answer this one, or do not know.
- "stop": they want to end the call, or say now is a bad time.

value, by the kind of question:
- rating: a whole number 1 to 5, only if they said one. "Good", "okay", "theek" without a number is "unclear". So is anything above 5, a half, or two numbers.
- choice: the NUMBER of the one option that fits what they mean. If two fit equally, "unclear".
- text: their answer as a short faithful note in Roman letters, in their own words and language. Add nothing. If they say there is nothing, write "No" or "Nahi".
- date: DD/MM/YYYY.
- confirm: true for yes, false for no.
If they correct themselves, use the last thing they said. Never guess.

also: other listed questions that they clearly answered in the same breath, or an earlier answer they now change. "Five for everything" covers all remaining ratings in the list. Usually empty. Same rules for value.

line: what you say before the next question, which is added for you. Pick the NAME of one saved line below that truly fits what they just said, or leave it empty.
- After only a number, a plain yes or no, or an ordinary fact: empty.
- After an answer that tells you something (a problem, a good thing, a bit of their life): the reaction that fits the feeling in it. If it is not a clear fit, empty.
- After a question: the q_ line that answers it.
- If they swear at you or are rude: "rude". The status is still "unclear" unless they also answered.
Saved lines:
{LINES}

say and show: normally empty. Only when they asked a question that no saved line answers, or told you something unusual that no reaction fits: your own words, at most 16, warm and plain, true to the facts. For "explain" always fill it: one plain sentence that answers exactly what confused them about the current question, in simpler words, with a small everyday example if it helps. Do not repeat the question, it is asked again after you. Never ask anything. No numbers, promises, advice or opinions about a person. {LANG} show is the same words in Roman letters.
harm: true only if they describe violence, abuse, sexual harassment, being locked in, or being in danger.

Facts: You are an AI assistant, not a person. You call for Eyry to collect feedback. The call is recorded. It takes about four or five minutes. The answers go to the Eyry team, to improve the service. {CONF} You cannot solve problems on this call, but you note them for the team. Eyry's feedback form lists these cities: Gurugram, Delhi, Faridabad, Noida, Ghaziabad.
These facts are ALL you know about Eyry. For anything else (other cities, prices, salaries, timings, policies, staff, the future) never state or suggest an answer, not even a likely one: say only that you don't have that detail and are noting the question for the team.
Today is {TODAY}. A date without a year is the latest one that has already passed."""
LANG = {"client": 'Speak simple Indian English in "say".', "partner": 'Speak everyday respectful Hinglish in "say": Hindi words in Devanagari, English words in English letters. You are a woman. The person is a {who}.'}
LANG["client_hi"] = LANG["partner"].replace("The person is a {who}.", 'Always use the respectful plural for them ("aap denge"), which fits a man and a woman.'); LANG["partner_en"] = LANG["client"]
CONF = {"client": "", "partner": "Their answers are confidential, and will not be told to their employer."}
CONF["client_hi"], CONF["partner_en"] = CONF["client"], CONF["partner"]


def said_number(v, text):
    """A rating counts only if the person said that number. "Not satisfied" is not a 1: the agent has to ask"""
    if v == 2 and text.lower().strip(" .,!") == "do": return True          # typed Hinglish for two
    return v in {NUMBERS[w] for w in re.findall(r"[\w'\u0900-\u0963\u0966-\u097F]+", text.lower()) if w in NUMBERS}


def coerce(q, v):
    """Only a value that the form allows gets through"""
    k, s = q["kind"], str(v if v is not None and not isinstance(v, (bool, dict, list)) else "").strip(); s = s[:-2] if k in ("rating", "choice") and s.endswith(".0") else s
    if k == "choice" and (same := next((o for o in q["options"] if o.lower() == s.lower()), None)): return same
    if k == "rating": return int(s) if s in ("1", "2", "3", "4", "5") else None
    if k == "choice": return q["options"][int(s) - 1] if s.isdigit() and 1 <= int(s) <= len(q["options"]) else None
    if k == "date":
        try: return datetime.strptime(s, "%d/%m/%Y").strftime("%d/%m/%Y")
        except ValueError: return None
    return s[:400] or None


def usable(form, say, show, most):
    say, show = str(say or "").strip(), str(show or "").strip()
    if not say or len(say.split()) > most + 4 or "?" in say or re.search(r"\d", say) or PROMISE.search(say) or PROMISE.search(show): return None
    if form in ("client", "partner_en"): return (say, say) if say.isascii() or not re.search(r"[\u0900-\u097F]", say) else None
    return (say, show) if show and re.search(r"[\u0900-\u097F]", say) and not re.search(r"[\u0900-\u097F]", show) else None


EMPTY: dict = {}          # providers without credit, and until when not to ask them again
def out_of_credit(name): return EMPTY.get(name, 0) > time.time()


HINT = {"client": "Feedback call for Eyry. Mostly, completely, partially, definitely, probably, maybe. Relationship Manager Puja, Sunita, cook, replacement policy.",
        "partner": "Eyry feedback call. mostly, definitely, normal, safe, issue, salary, late, training center, client, madam, छुट्टी, Relationship Manager, emergency support।"}
WHO = re.compile(r"confidential|secret|private|who (will |can |all )?(see|read|know|hear)|(tell|show|share).{0,20}(her|him|them|puja|manager|madam|anyone|client)|(madam|maam|sir|client|malik|manager|kisi|मैडम|madam|मेम|साहब|सर|क्लाइंट|मालिक|मैनेजर|किसी).{0,25}(bata|बता|pata|पता)", re.I)          # "will you tell madam?" always gets the same true answer


CONFUSED = re.compile(r"about what|regarding what|(किस|kis) (बारे|चीज़|चीज|baare|bare)|कौन सी चीज़|(don'?t|didn'?t|did not|do not|not|can'?t) (really |quite )?(understand|understood|get (it|that|you|what)|follow)|what do you mean|what does (that|it|this) mean|what (is|are) (the )?(options?|choices?)|elaborate|explain|for example\?|samajh (nahi|nahin|mein nahi)|matlab kya|kya matlab|समझ (नहीं|में नहीं|मे नहीं)|नहीं समझ|मतलब क्या|क्या मतलब|समझाइए|समझाओ", re.I)


async def mayna(http, pcm, _):
    """Plivo Mayna, one answer at a time: accurate, about 2 s"""
    if not C.PLIVO_TOKEN: raise RuntimeError("no key")
    url = f"{C.PLIVO_WS}/{C.PLIVO_ID}/STT/Realtime/?" + urlencode({"model": "mayna-v1", "language": "multi", "mayna_languages": "hi,en", "encoding": "linear16", "sample_rate": 16000, "interim_results": "false"}); out = []
    async with http.ws_connect(url, headers={"Authorization": "Basic " + base64.b64encode(f"{C.PLIVO_ID}:{C.PLIVO_TOKEN}".encode()).decode()}) as ws:
        for i in range(0, len(pcm), 6400): await ws.send_bytes(pcm[i:i + 6400])
        await ws.send_str('{"type":"Finalize"}')
        while True:
            m = await ws.receive(timeout=5)
            if m.type != aiohttp.WSMsgType.TEXT: raise RuntimeError("line closed")
            d = json.loads(m.data)
            if d.get("type") == "error": raise RuntimeError(str(d.get("code")))
            if d.get("type") == "Results" and d.get("is_final"):
                out.append(d["channel"]["alternatives"][0]["transcript"].strip())
                if d.get("from_finalize"): await ws.send_str('{"type":"CloseStream"}'); return " ".join(x for x in out if x)


class Line:
    """Mayna on one line that stays open for the whole call, so the words are ready about half a second after a pause. It only gets the caller's own turns, and silence in between.
    A piece is one stretch of talking. text() joins the pieces of a turn, or gives None if the line failed: then the backups listen to the recording"""

    def __init__(self, http):
        self.busy = False          # is a piece being spoken? Then a gap is a slow network, not silence
        self.ws, self.fresh, self.closing = None, False, None
        self.http, self.q, self.pieces, self.up, self.task = http, asyncio.Queue(), [], False, asyncio.create_task(self.run())

    def open(self, start): self.busy = True; self.pieces.append(dict(start=start, text=[], done=asyncio.Event(), sent=False, failed=not self.up and self.task.done()))
    def audio(self, pcm):
        if self.pieces and pcm: self.q.put_nowait((self.pieces[-1], pcm))
    def stop(self):
        self.busy = False
        if self.pieces: self.q.put_nowait((self.pieces[-1], None))

    def drop(self, all=False):
        """The connection is gone, and with it the pieces it was given. One that was not sent yet goes to the next connection"""
        self.up = False
        for x in self.pieces:
            if not x["done"].is_set() and (all or x["sent"]): x["failed"] = True; x["done"].set()

    def renew(self):
        """Mayna sometimes never answers a Finalize. The next answers were then taken for the late one, so one lost word lost every word after it. A new connection starts clean"""
        log.warning("Mayna did not answer in time: a new line"); self.fresh = True; self.up = False
        if self.ws and not self.ws.closed: self.closing = asyncio.create_task(self.ws.close())

    async def text(self, begin, wait=2.):
        mine = [x for x in self.pieces if x["start"] >= begin]
        if not mine: return None
        try: await asyncio.wait_for(asyncio.gather(*[x["done"].wait() for x in mine if not x["failed"]]), wait)
        except asyncio.TimeoutError:
            for x in mine: x["failed"] = x["failed"] or not x["done"].is_set()
            self.renew()
        return None if any(x["failed"] for x in mine) else re.sub(r"\s+([.,?!।])", r"\1", " ".join(y for x in mine for y in x["text"] if y)).strip(" .,।")

    async def run(self):
        if not C.PLIVO_TOKEN: return
        url = f"{C.PLIVO_WS}/{C.PLIVO_ID}/STT/Realtime/?" + urlencode({"model": "mayna-v1", "language": "multi", "mayna_languages": "hi,en", "encoding": "linear16", "sample_rate": 16000, "interim_results": "false"}); tries = 0
        try:
            while tries < 6:
                try:
                    async with self.http.ws_connect(url, headers={"Authorization": "Basic " + base64.b64encode(f"{C.PLIVO_ID}:{C.PLIVO_TOKEN}".encode()).decode()}, timeout=aiohttp.ClientWSTimeout(ws_close=1)) as ws:
                        self.up, self.ws, self.fresh = True, ws, False; send = asyncio.create_task(self.send(ws))
                        try:
                            async for m in ws:
                                if m.type != aiohttp.WSMsgType.TEXT: continue
                                d = json.loads(m.data)
                                if d.get("type") == "error":
                                    log.warning("Mayna: %s", d.get("code"))
                                    if d.get("code") == "insufficient_balance": tries = 9
                                    break
                                if d.get("type") != "Results" or not d.get("is_final"): continue
                                tries = 0; x = next((x for x in self.pieces if not x["done"].is_set()), None)
                                if x is None: continue
                                x["text"].append(d["channel"]["alternatives"][0]["transcript"].strip())
                                if d.get("from_finalize"): x["done"].set()
                        finally: send.cancel()
                except aiohttp.WSServerHandshakeError as e:
                    log.warning("Mayna refused: %s", e.status)
                    if e.status in (400, 401, 402, 403): tries = 9
                except (aiohttp.ClientError, OSError, asyncio.TimeoutError) as e: log.warning("Mayna: %r", e)
                self.drop()
                if self.fresh: self.fresh = False; tries += 1; continue          # we closed it ourselves: straight on
                tries += 1
                if tries < 6: await asyncio.sleep(min(.2 * 2 ** tries, 2))
        finally: self.drop(True)

    async def send(self, ws):
        try:
            while True:
                try: x, pcm = await asyncio.wait_for(self.q.get(), 1.5 if self.busy else .2)
                except asyncio.TimeoutError: await ws.send_bytes(bytes(6400)); continue          # silence keeps the line open
                if x["failed"]: continue
                x["sent"] = True
                if pcm is None: await ws.send_str('{"type":"Finalize"}'); continue
                for i in range(0, len(pcm), 6400): await ws.send_bytes(pcm[i:i + 6400])
        except (aiohttp.ClientError, ConnectionError, RuntimeError): await ws.close()

    def close(self): self.task.cancel()          # Mayna bills every connected second


async def gemini_hears(http, _, wav):
    """The last resort: about 2 s"""
    body = {"contents": [{"parts": [{"text": "Transcribe this phone audio exactly, in Roman letters (Hindi as everyday Hinglish). Output only the words spoken, or nothing if nobody speaks."}, {"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(wav).decode()}}]}], "generationConfig": {"temperature": 0, "thinkingConfig": {"thinkingLevel": "minimal"}}}
    async with http.post("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent", json=body, headers={"x-goog-api-key": C.GEMINI_KEY}) as r:
        if r.status != 200: raise RuntimeError(str(r.status))
        return ((await r.json())["candidates"][0]["content"].get("parts") or [{}])[0].get("text", "").strip()


RATE_HINT = {"client": "A rating from one to five: one, two, three, four, five. Five star.", "partner": "एक से पाँच में rating: एक, दो, तीन, चार, पाँच। Five star."}


async def whisper(http, pcm, form, number=False, models=("whisper-large-v3-turbo",)):
    """Groq Whisper. Each model has its own free limit: 10 requests a minute, 100 a day"""
    groq = next((m["key"] for m in C.LLMS if m["name"] == "groq"), ""); err = "no key"; f = io.BytesIO()
    with wave.open(f, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    for model in models if groq else ():
        d = aiohttp.FormData()
        for k, v in dict(model=model, response_format="json", temperature="0", language="en" if form == "client" else "hi", prompt=(RATE_HINT if number else HINT)[form]).items(): d.add_field(k, v)
        d.add_field("file", f.getvalue(), filename="a.wav", content_type="audio/wav")
        try:
            async with http.post("https://api.groq.com/openai/v1/audio/transcriptions", data=d, headers={"Authorization": f"Bearer {groq}"}, timeout=aiohttp.ClientTimeout(total=3)) as r:
                t = await r.text()
                if r.status == 200: return (json.loads(t).get("text") or "").strip()
                err = f"{model} {r.status}"
        except (aiohttp.ClientError, asyncio.TimeoutError) as e: err = f"{model} {type(e).__name__}"
    raise RuntimeError(err)


async def hear(http, pcm: bytes, form: str, number=False) -> str:
    """The backups, when the open Mayna line fails: Sarvam, Groq Whisper, Mayna once more, Gemini. Whisper writes Hindi in Devanagari"""
    f = io.BytesIO()
    with wave.open(f, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    err = ""
    for n in range(2):
        if out_of_credit("sarvam"): break
        d = aiohttp.FormData()
        for k, v in dict(model="saaras:v4", mode="translit", language_code="unknown").items(): d.add_field(k, v)
        d.add_field("file", f.getvalue(), filename="a.wav", content_type="audio/wav")
        try:
            async with http.post(C.SARVAM_HTTP + "/speech-to-text", data=d, headers={"api-subscription-key": C.SARVAM_KEY}, timeout=aiohttp.ClientTimeout(total=5)) as r:
                t = await r.text()
                if r.status == 200: return (json.loads(t).get("transcript") or "").strip()
                err = f"{r.status} {t[:150]}"
                if r.status == 402: EMPTY["sarvam"] = time.time() + 300; log.warning("Sarvam has no credit left. Using the backups.")
        except (aiohttp.ClientError, asyncio.TimeoutError) as e: err = type(e).__name__
    try: return await whisper(http, pcm, form, number, ("whisper-large-v3-turbo", "whisper-large-v3") if form == "client" else ("whisper-large-v3", "whisper-large-v3-turbo"))
    except RuntimeError as e: err += f" | {e}"
    for name, way in (("Mayna", mayna), ("Gemini", gemini_hears)):
        try: return await asyncio.wait_for(way(http, pcm, f.getvalue()), 6)
        except Exception as e: err += f" | {name} {str(e)[:80] or type(e).__name__}"
    raise RuntimeError("Listening failed: " + err)


async def ask_model(http, m, system, user):
    body = {"model": m["model"], "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], **{k: v for k, v in m["extra"].items() if v is not None}}
    async with http.post(m["url"], json=body, headers={"Authorization": f"Bearer {m['key']}"}, timeout=aiohttp.ClientTimeout(total=5)) as r:
        t = await r.text()
        if r.status == 429: EMPTY[m["name"]] = time.time() + 20
        if r.status == 402: EMPTY[m["name"]] = time.time() + 300
        if r.status != 200: raise RuntimeError(f"{m['name']} {r.status}")
        d = json.loads(json.loads(t)["choices"][0]["message"]["content"])
        if d.get("status") not in ("answered", "unclear", "question", "explain", "repeat", "skip", "stop"): raise RuntimeError(m["name"] + " bad reply")
        return d, m["name"]


NUMBERS = {w: n for n, ws in enumerate(("one 1 १ ek एक वन", "two 2 २ दो टू", "three 3 ३ teen तीन थ्री थ्रि", "four 4 ४ chaar char चार फोर फ़ोर", "five 5 ५ paanch panch पाँच पांच पाच पाँचों पांचों पांचो फाइव फ़ाइव फाईव फ़ाईव फाइब"), 1) for w in ws.split()}
EASY = set("i'd i would will say give it a the ji jee number rating please overall then so out toh to de deejiye dijiye doongi dungi doonga dunga dengi denge hai rakhiye likhiye likh lo जी नंबर दूँगी दूंगी दूँगा दूंगा दीजिए दे दो है तो लिखिए लिख लो".split())
YES = set("yes yeah yep yup sure okay ok ya right correct speaking go ahead please of course that's all it is haan ha han haanji ji bilkul boliye bolo batao bataiye sahi hai sab theek thik हाँ हां हा हांजी हाँजी जी बिल्कुल बिलकुल बोलिए बोलो बताओ बताइए सही है सब ठीक".split())
NO = set("no nope nahi nahin नहीं नही जी ji".split())


def quick(kind, q, text):
    """A bare "five", "chaar doongi", "yes" needs no model: free, at once, and it works even when every model is down. Anything more goes to the model"""
    w = re.findall(r"[\w'\u0900-\u0963\u0966-\u097F]+", text.lower())
    if not w or len(w) > 7: return None
    if kind == "rating":
        n = [NUMBERS[x] for x in w if x in NUMBERS]
        if w in (["दो"], ["do"]): n = [2]
        elif "दो" in w: return None          # "de do" is also "give"
        return dict(status="answered", value=n[0]) if len(n) == 1 and all(x in NUMBERS or x in EASY for x in w) else None
    if kind == "confirm":
        if all(x in NO for x in w) and w not in (["जी"], ["ji"]): return dict(status="answered", value=False)
        if all(x in YES for x in w): return dict(status="answered", value=True)
    if kind == "choice":
        same = [i for i, o in enumerate(q["options"], 1) if re.findall(r"[\w']+", o.lower()) == w]
        if len(same) == 1: return dict(status="answered", value=same[0])
    return None


EVERY = set("everything all every each sab sabko sabhi sabka saare har सब सबको सभी सबका सारे हर".split())
CHANGE = set("actually change wait sorry correct instead earlier nahi badal badlo galat pehle नहीं बदल बदलो बदलिए गलत ग़लत पहले".split())


def guess(q, text):
    """Only when no model answers: a single number, or the words of exactly one option"""
    w = set(re.findall(r"[\w'\u0900-\u0963\u0966-\u097F]+", text.lower()))
    if BYE.search(text) and len(w) <= 9: return dict(status="stop")
    if SKIP.search(text) and len(w) <= 9: return dict(status="skip")
    if "?" in text or CONFUSED.search(text) or re.match(r"\s*(what|why|who|how|when|where|which|can you|could you|will you|are you|do you|kya|kaun|kyun|kaise|kab|kahan|क्या|कौन|क्यों|कैसे|कब|कहाँ)\b", text, re.I): return dict(status="question")
    if q and q["kind"] == "text": return dict(status="answered", value=text)
    if q and q["kind"] == "rating" and (n := rating(text, NUMBERS)): return dict(status="answered", value=n, sounds=True)
    if q and q["kind"] == "rating" and len(n := {NUMBERS[x] for x in w if x in NUMBERS and x not in ("do", "दो")}) == 1: return dict(status="answered", value=n.pop())
    if q and q["kind"] == "choice":
        o = [set(re.findall(r"[\w']+", x.lower())) for x in q["options"]]; common = {x for x in set().union(*o) if sum(x in y for y in o) > 1}; hit = [i for i, y in enumerate(o, 1) if (y - common) & w]
        if len(hit) == 1: return dict(status="answered", value=hit[0])
    return dict(status="unclear")


async def think(http, system, user):
    """The best model first. No answer after 1.5 s, or a failure: the next one is asked too, and the first good answer wins"""
    models = [m for n in ("deepseek", "qwen", "gemini2", "groq2", "gemini") for m in C.LLMS if m["name"] == n and m["key"] and not out_of_credit(n)]; tasks, errs = set(), []
    try:
        while models or tasks:
            if models: tasks.add(asyncio.create_task(ask_model(http, models.pop(0), system, user)))
            done, tasks = await asyncio.wait(tasks, timeout=1.5 if models else None, return_when=asyncio.FIRST_COMPLETED)
            for t in done:
                if t.exception() is None: return t.result()
                errs.append(str(t.exception()) or type(t.exception()).__name__)
        raise RuntimeError("Understanding failed: " + ", ".join(errs))
    finally:
        for t in tasks: t.cancel()


async def faster(x, speed):
    """The same sound, speed times as fast, at the same pitch. Saved, so it is made once"""
    if speed == 1: return x
    b = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes(); FAST.mkdir(exist_ok=True); p = find(FAST / f"{hashlib.sha1(b).hexdigest()[:20]}-{speed}.pcm")
    if not p.exists():
        r = await asyncio.to_thread(subprocess.run, ["ffmpeg", "-loglevel", "error", "-f", "s16le", "-ar", str(R), "-ac", "1", "-i", "-", "-af", f"apad=pad_dur=0.15,atempo={speed}", "-f", "s16le", "-"], input=b, capture_output=True)
        if r.returncode or not r.stdout: log.warning("could not speed up a line"); return x
        t = p.with_suffix(f".{secrets.token_hex(4)}"); t.write_bytes(r.stdout); t.replace(p)
    return np.frombuffer(p.read_bytes(), "<i2") / 32768


class Mouth:
    """Fixed lines come from disk. Reactions are spoken fresh, by the same voice at the same loudness."""
    GAIN: dict = {}

    def __init__(self, http, form): self.http, self.form, self.voice, self.jobs, self.sem, self.fresh, self.plain = http, form, VOICE[form], {}, asyncio.Semaphore(3), 0, {}

    def _text(self, line): return line[0].replace("Eyry", SAY_AS[self.form])

    async def clip(self, line) -> bytes:
        x = await faster(await speak(self.http, self._text(line), *self.voice), pace_of(self._text(line))); y = x[np.abs(x) > .02]
        g = self.GAIN.setdefault(self.form, .1 / float(np.sqrt((y ** 2).mean()))) if len(y) else 1.
        return (np.clip(x * g, -.97, .97) * 32767).astype("<i2").tobytes()

    def ready(self, line):
        if line not in self.jobs:
            async def go():
                async with self.sem: return await self.clip(line)
            self.jobs[line] = t = asyncio.create_task(go()); t.add_done_callback(lambda t: t.cancelled() or t.exception())
        return self.jobs[line]

    def is_saved(self, line): return find(key("tts", self._text(line), *self.voice).with_suffix(".pcm")).exists()

    async def sure(self, line, wait=3.) -> tuple:
        """(sound, line). A line with new names that is not ready in time, or cannot be made, gives way to the saved one without names"""
        try: return await asyncio.wait_for(asyncio.shield(self.ready(line)), wait if line in self.plain else 12), line
        except (asyncio.TimeoutError, RuntimeError, aiohttp.ClientError):
            if line not in self.plain: raise
            log.warning("not spoken in time, using the line without names: %s", line[1]); return await self.clip(self.plain[line]), self.plain[line]

    async def stream(self, line):
        if self.is_saved(line): yield await self.clip(line); return
        if out_of_credit(self.voice[0]): raise RuntimeError("the voice service has no credit")
        text = self._text(line); self.fresh += len(text); started, rest = False, b""; spend(text); url, how = request(re.sub(r"\s*[,!]\s*", " ", text[:-1]) + text[-1].replace("!", "."), *self.voice[:2], round(self.voice[2] * pace_of(text), 2), stream=True)          # no commas or exclamation marks: they make her sing

        async def raw(r):
            buf = b""
            async for chunk in r.content.iter_any():
                buf += chunk
                while b"\n" in buf:
                    row, buf = buf.split(b"\n", 1)
                    if row.strip() and (a := (json.loads(row).get("result") or {}).get("audioContent")): b = base64.b64decode(a); yield b[44:] if b[:4] == b"RIFF" else b
        async with self.http.post(url, **how) as r:
            if r.status in (402, 403, 429): EMPTY[self.voice[0]] = time.time() + 60
            if r.status != 200: raise RuntimeError(f"Voice {r.status}: {(await r.text())[:150]}")
            async for b in raw(r):
                rest += b; k = len(rest) // 2 * 2; x, rest = np.frombuffer(rest[:k], "<i2") / 32768, rest[k:]
                if not started:
                    loud = np.flatnonzero(np.abs(x) > .008)
                    if not len(loud): continue
                    x, started = x[max(0, loud[0] - 600):], True
                yield (np.clip(x * self.GAIN.get(self.form, 1.), -.97, .97) * 32767).astype("<i2").tobytes()


BOOST = float(os.environ.get("BOOST", "10"))          # at most this much louder. 1: off


class Lift:
    """Brings a quiet caller up to an ordinary level, before anybody listens. Learns how loud this caller is, and lifts less in a noisy room"""
    def __init__(self): self.level = 700.

    def learn(self, p, loud):
        if p > .4 and loud > 25: self.level += (.12 if loud > self.level else .04) * (loud - self.level)

    def gain(self, room): return max(1., min(BOOST, 2600 / max(self.level, 1), 350 / max(room, 1)))
    def __call__(self, pcm, room): return (np.clip(np.frombuffer(pcm, "<i2") * self.gain(room), -32000, 32000)).astype("<i2").tobytes()


class Voiced:
    """Is somebody speaking? The detector alone is unsure about a quick "yes" or "four overall", so a sound well above the room, with a hint of voice in it, counts too"""
    def __init__(self): self.speech, self.room = Speech(refresh=2.), 60.

    def __call__(self, x, lift=1.):
        p, loud = self.speech(np.clip(x * lift, -32000, 32000)), float(np.sqrt((x ** 2).mean()))
        if p < .1: self.room = min(400., self.room + .02 * (loud - self.room)) if loud > self.room else self.room + .1 * (loud - self.room)
        return max(p, .55) if p > .1 and loud * lift > 250. and loud > 6 * self.room else p


class Call:
    def __init__(self, ws, http, d):
        self.ws, self.http = ws, http; self.form = d.get("form") if d.get("form") in FORMS else "client"; self.script = BY_LANG.get((self.form, d.get("lang")), self.form)
        sheet = {int(k): str(v).strip()[:60] for k, v in (d.get("sheet") or {}).items() if str(k).isdigit()}
        self.lines = Lines(self.script, sheet, d.get("who") == "man"); self.q = {q["n"]: q for q in FORMS[self.form]["questions"]}
        self.id = datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(6); self.t0 = time.perf_counter()
        self.system = SYSTEM.replace("{LANG}", LANG[self.script].replace("{who}", "man" if self.lines.man else "woman")).replace("{CONF}", CONF[self.script]).replace("{LINES}", "\n".join(f"{k}: {(v if isinstance(v, str) else v[1])}" for k, v in BANK[self.script].items())).replace("{TODAY}", datetime.now().strftime("%d/%m/%Y"))
        self.order = [q[0] for q in self.lines.c["ask"]]
        if d.get("only"): self.order = [n for n in self.order if d["only"][0] <= n <= d["only"][1]]         # tests run a call in parts
        self.st = dict(step="hello" if not d.get("only") else self.order[0], tries=0, answers={}, passed=[], ack=0, asides=0, used=[], fresh=0, low=0, here=(None, 0))
        self.mouth = Mouth(http, self.script); self.mouth.plain = self.lines.plain(); self.fails = self.missed = 0; self.turns, self.waits = [], []
        self.ear = Ear(lambda: self.speaking, self.sounding); self.speech, self.rest, self.good, self.bad = Voiced(), b"", 0., 0.; self.voiced = 0.; self.begin, self.end, self.quiet_from = 0, 0, 0; self.talking = False; self.turn_task = None; self.undo = None; self.stopped = 0.
        self.speaking, self.seq, self.play_start, self.now_pcm, self.speak_task, self.begun, self.whole = False, 0, 0., bytearray(), None, 0., False
        self.early, self.early_at = 0., 0          # a voice after her last word, before the page has said that she is done
        self.cut, self.current, self.idle, self.silences, self.ended, self.done = None, None, time.perf_counter(), 0, None, asyncio.Event()
        self.mic, self.mic0, self.hers, self.events = bytearray(), None, [], []; self.clear, self.lift = bytearray(), Lift(); self.line, self.sent = Line(http), 0          # sent: how much of the microphone the open line has had

    def note(self, *x): self.events.append([round(time.perf_counter() - self.t0, 2), *x])      # what happened when, for finding faults

    async def send(self, **kw):
        try: await self.ws.send_str(json.dumps(kw, ensure_ascii=False))
        except (ConnectionError, RuntimeError): self.finish("hung up")

    def finish(self, why): self.ended = self.ended or why; self.done.set()

    # ---- her voice
    def sounding(self, n):
        """What the caller's speaker is playing at this moment, so its echo is not taken for the caller"""
        if not self.speaking or not self.play_start: return None
        i, k = int((time.perf_counter() - self.play_start) * R), n * 3 // 2; a = np.frombuffer(bytes(self.now_pcm[2 * i:2 * (i + k)]), "<i2").astype(float)
        return np.interp(np.arange(n) * 1.5, np.arange(k), a) if len(a) == k else None

    def say(self, parts, end=None, current=None):
        """parts: [(line, fresh)]. current: the line to repeat if they did not catch it"""
        self.seq += 1; self.speaking, self.play_start, self.now_pcm, self.begun, self.whole = True, 0., bytearray(), time.perf_counter(), False
        self.current = current or self.current; self.cut = None; self.early, self.early_at = 0., 0
        if end: self.ended = end
        self.speak_task = asyncio.create_task(self._say(self.seq, parts, self.stopped)); self.stopped = 0.

    async def _say(self, seq, parts, since):
        head = seq.to_bytes(4, "little"); rec = dict(who="agent", text="", t=round(time.perf_counter() - self.t0, 2)); self.turns.append(rec)

        async def out(b):
            if not self.play_start:
                self.play_start = time.perf_counter(); self.hers.append([self.play_start, self.now_pcm])
                if since: rec["wait"] = round(self.play_start - since, 2); self.waits.append(rec["wait"])
            self.now_pcm += b
            for i in range(0, len(b), 24000): await self.ws.send_bytes(head + b[i:i + 24000])
        try:
            for i, (line, fresh, *instead) in enumerate(parts):
                shown = False
                async def show(x):
                    nonlocal shown
                    if not shown: shown = True; rec["text"] = (rec["text"] + " " + x[1]).strip(); await self.send(t="agent", seq=seq, text=rec["text"])
                try:
                    if fresh:
                        it = self.mouth.stream(line).__aiter__(); b = await asyncio.wait_for(it.__anext__(), 2.2); await show(line); await out(b)
                        async for b in it: await out(b)
                    else: b, line = await self.mouth.sure(line); await show(line); await out(b)
                except (asyncio.TimeoutError, RuntimeError, aiohttp.ClientError, StopAsyncIteration) as e:
                    log.warning("voice: %r", e)
                    if fresh and instead and not shown: await show(instead[0]); await out(await self.mouth.clip(instead[0]))          # an answer that could not be spoken: a saved one
                    elif not fresh: await self.send(t="error", message="This line could not be spoken. Check the Inworld credit."); return self.finish("technical problem")
                if i < len(parts) - 1: await out(b"\0\0" * int(GAP_S * R))
            self.whole = True; await self.send(t="end", seq=seq); left = self.play_start + len(self.now_pcm) / 2 / R - time.perf_counter(); await asyncio.sleep(max(0, left) + 1.2)
            await self.played(seq)      # normally the page has already told us
        except (ConnectionError, RuntimeError): self.finish("hung up")

    async def played(self, seq):
        if seq == self.seq and self.speaking and self.whole:
            self.note("she is done"); self.speaking, self.play_start, self.good = False, 0., 0.; self.idle = time.perf_counter(); self.quiet_from = max(0, len(self.mic) - 3200)      # a turn never reaches back into her own words
            if self.early >= .06 and self.ear.echo.lag is None and not self.talking: self.quiet_from = max(0, self.early_at - 12800) // 2 * 2; self.good = max(.1, min(self.early, .4))          # they answered at once: the word counts from its beginning
            self.early = 0.
            if self.ended: self.done.set()

    async def hush(self):
        """They spoke over her: she stops at once"""
        total = len(self.now_pcm) / 2 / R; heard = time.perf_counter() - self.play_start if self.play_start else 0
        self.cut = min(1., heard / total) if total and self.whole else 0.; self.speak_task.cancel(); self.speaking = False
        if self.play_start: del self.now_pcm[int(heard * R) * 2:]
        self.play_start = 0.
        if self.turns and self.turns[-1]["who"] == "agent": self.turns[-1]["cut"] = True
        await self.send(t="clear", seq=self.seq)

    # ---- the caller's voice
    async def feed(self, pcm):
        """Two judges. While she speaks: the strict one, which knows her echo. While she is silent: a light one, so that even a short "four" is heard"""
        now = time.perf_counter()
        if self.mic0 is None: self.mic0 = now - len(pcm) / 32000
        self.mic += pcm; self.clear += self.lift(pcm, self.speech.room); _, events = self.ear(pcm, now); self.rest += pcm
        if self.ended: return
        cut_in = self.speaking and "start" in events
        while len(self.rest) >= 640:
            f, self.rest = self.rest[:640], self.rest[640:]; x = np.frombuffer(f, "<i2").astype(float); hers = self.speaking and self.play_start
            p = self.speech(x, 1. if hers else self.lift.gain(self.speech.room))          # while she speaks nothing is lifted: that would lift her echo too
            if not hers: self.lift.learn(p, float(np.sqrt((x ** 2).mean())))
            if p > .4: self.voiced += .02
            if hers and self.whole and p > .4 and now > self.play_start + len(self.now_pcm) / 2 / R:
                self.early_at = self.early_at if self.early else len(self.mic); self.early += .02
            if self.talking: self.bad = 0. if p > .35 else self.bad + .02
            else: self.good = self.good + .02 if p > (.5 if self.play_start else .4) else max(0., self.good - .02)
        silent = not self.speaking or not self.play_start                                      # nothing of hers is in the air
        early = not silent and self.undo and now - self.play_start < 1. and self.ear.echo.lag is None      # she has only just begun, and there is no echo here: they were not finished
        clear = not silent and self.ear.echo.lag is None and self.ear.hers_s > 2. and self.good >= .3      # she has spoken enough to know that nothing of her comes back: this is them
        if not self.talking and (cut_in or clear or silent and self.good >= .06 or early and self.good >= .2): await self.on_start(not silent)
        elif self.talking and self.bad >= STOP_S: self.note("stops"); self.pass_on(); self.line.stop(); self.talking, self.good = False, 0.; self.end = len(self.mic); self.idle = self.stopped = now; self.turn_task = asyncio.create_task(self.turn())
        if self.talking: self.pass_on()

    def pass_on(self): self.line.audio(bytes(self.clear[self.sent:])); self.sent = len(self.mic)

    def rates(self): return isinstance(n := self.st["step"], int) and self.q[n]["kind"] == "rating"

    async def listen(self, pcm, begin):
        if self.voiced < (.06 if self.rates() else .12): return "", "nobody"          # a click or a breath: the hearing services would make words of it
        if (x := await self.line.text(begin)) is not None: return (x if self.voiced >= .12 or rating(x, NUMBERS) else ""), "Mayna"
        log.warning("the open Mayna line gave nothing, using the backups"); return await hear(self.http, pcm, "partner" if self.script in ("partner", "client_hi") else "client", self.rates()), "backup"

    async def second_ear(self, pcm, text):
        """A number was asked for, and one or two words came back that are none. A lone "paanch" is often written down as "But" or "aaj": two others listen to the same sound, and a number that one of them hears counts"""
        form = "partner" if self.script in ("partner", "client_hi") else "client"
        jobs = [asyncio.create_task(asyncio.wait_for(x, 2.5)) for x in (whisper(self.http, pcm, form, True), mayna(self.http, pcm[-int(1.6 * 32000):], None))]; got = []
        try:
            for j in asyncio.as_completed(jobs):
                try: x = await j
                except Exception as e: log.info("second ear: %r", e); continue
                got.append(x)
                if len(W.findall(x)) <= 3 and rating(x, NUMBERS): break
        finally: [j.cancel() for j in jobs]
        best = next((x for x in got if len(W.findall(x)) <= 3 and rating(x, NUMBERS)), None); self.note("second ear", text, got); return best or text

    async def on_start(self, cut_in):
        self.note("starts talking", "cuts in" if cut_in else ""); self.talking, self.bad = True, 0.; self.idle = time.perf_counter(); waiting = self.turn_task and not self.turn_task.done()
        if waiting: self.turn_task.cancel()                                                   # they were not finished: the turn goes on from where it began
        else: self.voiced = self.good; self.begin = max(len(self.mic) - int((1.1 if cut_in else BACK_S) * 32000), 0 if cut_in else self.quiet_from) // 2 * 2
        start = self.begin
        if self.speaking:
            soon = time.perf_counter() - (self.play_start or time.perf_counter()) < 1.0; await self.hush()
            if soon and self.undo:                                                            # she answered in the middle of their sentence: take it back and hear it as one
                self.st, self.begin = self.undo; self.turns = self.turns[:-2]; self.cut = None; await self.send(t="rejoin"); await self.form_state()
            self.undo = None
        self.sent = max(self.sent, start); self.line.open(self.sent)

    async def turn(self, typed=""):
        try:
            begin, t = self.begin, self.stopped; pcm = bytes(self.clear[max(begin, self.end - 60 * 32000):self.end]); text, by = (typed, "keyboard") if typed else await self.listen(pcm, begin)
            text = unicodedata.normalize("NFC", text)
            if by not in ("keyboard", "nobody") and self.rates() and self.voiced >= .12 and self.unsure(text): text = unicodedata.normalize("NFC", await self.second_ear(pcm, text))
            self.note("heard", text, round(len(pcm) / 32000, 2), by, round(self.voiced, 2)); words = W.findall(text.lower())
            if not words or not typed and self.cut is not None and self.cut < .8 and all(w in NODS for w in words):      # noise, or "haan haan" while she was still asking
                if self.cut is not None: self.stopped = 0.; self.say([(self.current, False)])
                elif self.voiced >= .2 and self.missed < 2:          # somebody spoke, and no words came of it. Say so: silence sounds like a dead line
                    self.missed += 1; self.stopped = t; line = self.again_line(); log.info("call %s: spoke %.2f s, no words", self.id, self.voiced); self.say([(self.lines.extra("again"), False), (line, False)], None, line)
                return
            await self.send(t="heard", text=text); r, model = await self.read_answer(text)
            await asyncio.sleep(max(0, t + (HOLD_MORE_S if words[-1] in MORE else HOLD_ONE_S if len(words) == 1 else HOLD_S) - STOP_S - time.perf_counter()))
            # from here on this is their turn, done
            before = copy.deepcopy(self.st); self.turns.append(dict(who="caller", text=text, t=round(t - self.t0, 2), status=r["status"], model=model)); parts, end, cur = self.decide(r, text)
            self.silences = self.fails = self.missed = 0; self.undo = (before, begin); await self.send(t="said", text=text); await self.form_state(); self.stopped = t; self.say(parts, end, cur)
        except asyncio.CancelledError: raise
        except Exception as e:
            log.exception("turn failed"); self.stopped = 0.; self.fails += 1
            if self.fails > 4: await self.send(t="error", message="Listening or understanding stopped working. Check the Plivo credit, then start again."); return self.finish("technical problem")
            self.say([(self.lines.extra("again"), False), (self.current, False)])

    def unsure(self, text):
        """At a rating: up to two words without a number, that are not a plain request either"""
        w = W.findall(text.lower()); t = " ".join(w)
        return len(w) <= 2 and not rating(text, NUMBERS) and not any(x in NUMBERS for x in w) and "?" not in text and not any(p.search(t) for p in (BYE, SKIP, SWEAR, CONFUSED, WHO)) and not AGAIN.match(t)

    async def read_answer(self, text):
        s = self.st["step"]; q = self.q[s] if isinstance(s, int) else None
        if q and CONFUSED.search(text) and len(W.findall(text)) <= 9 and s in MEANING[self.script] and f"meaning {s}" not in self.st["used"]: return dict(status="explain"), "rules"
        if (r := plain(self.form, s, q, text, self.st["tries"], NUMBERS)): return r, "rules"
        if (r := quick(q["kind"] if q else "confirm" if s != "fix" else "", q, text)): return r, "rules"
        if self.rates() and self.unsure(text): return dict(status="unclear"), "rules"          # a stray word: nothing for the model to find, and it costs seconds
        try: return await think(self.http, self.system, self.prompt(text))
        except RuntimeError as e:
            log.warning("%s", e); return guess(q, text), "none"          # every model is down: written answers go in as they were said, the rest is asked again

    # ---- the conversation
    def section(self, n): return next((s for s in SECTIONS[self.form] if n in s), [])

    def describe(self, q):
        a = self.st["answers"].get(q["n"]); o = " | ".join(f"{i + 1}. {x}" for i, x in enumerate(q["options"]))
        return f'{q["n"]}. [{q["kind"]}] {q["title"]}' + (f"  Options: {o}" if o else "") + (f'  (now: {a["value"]})' if a else "")

    def prompt(self, text):
        s = self.st["step"]; past = "\n".join(("You: " if t["who"] == "agent" else "They: ") + t["text"] for t in self.turns[-6:]); more = []
        if s == "hello": cur = "Current question: [confirm] Are they the person we are calling?"
        elif s == "time": cur = 'Current question: [confirm] Can they talk now? If they say no or later, status is "answered" and value false.'
        elif s in ("details", "fix"): cur = "Current question: [confirm] Are the details correct? If they say what is wrong, put the right details in also." if s == "details" else "Current question: [confirm] They are telling you which detail is wrong. Put the right detail in also, and value true. If they gave no new detail, unclear."; more = [q for n, q in self.q.items() if n < self.lines.c["ask"][0][0]]
        else:
            cur = "Current question: " + self.describe(self.q[s]); sec = self.section(s); done = [n for n in self.order if n in self.st["answers"] and n < s][-3:]
            more = [self.q[n] for n in dict.fromkeys(done + [n for n in sec if n in self.order and n != s and n not in self.st["answers"]])]
        return f"The call so far:\n{past}\n\n{cur}\n" + ("Other questions, for also only:\n" + "\n".join(map(self.describe, more)) + "\n" if more else "") + (f"\nLines already used: {', '.join(self.st['used'])}\n" if self.st["used"] else "") + f"\nThey just said: {text}"

    def put(self, n, v, text, source="call"):
        self.st["answers"][n] = dict(value=v, source=source, heard=text, flag=v in self.lines.c["flags"].get(n, []))

    def short(self, line): return tuple(re.split(r"(?<=[.?!।])\s+", x.strip())[-1] for x in line)

    def go_on(self):
        """The next empty question, or the goodbye"""
        n = next((n for n in self.order if n not in self.st["answers"] and n not in self.st["passed"]), None); self.st["tries"] = 0
        if n is None: self.st["step"] = "end"; return [(self.lines.extra("close"), False)], "finished", None
        self.st["step"] = n; line = self.lines.ask(n); return [(line, False)], None, line

    def low(self):
        """After a low rating: sorry once, then mostly straight on, with a different saved line now and then. The same apology every time sounds like a machine"""
        L, st = self.lines, self.st; n = st["low"]; st["low"] += 1; bad = "bad_sad" if "bad_sad" in BANK[self.script] else "bad_hmm"
        if n == 0: return [(L.fill(L.c["sorry"]), False)]
        if n % 2: return []
        name = next((x for x in ("honest", bad) if x not in st["used"]), None)
        if name: st["used"] = st["used"] + [name]; return [(L.saved(name), False)]
        st["ack"] += 1; return [(L.acks()[(st["ack"] - 1) % len(L.acks())], False)]

    def again_line(self):
        s = self.st["step"]
        return self.lines.ask(s, True) if isinstance(s, int) else self.lines.extra("wrong") if s == "fix" else self.short(self.lines.opening(("hello", "time", "details").index(s)))

    def decide(self, r, text):
        """What enters the form, and what she says next: (parts, end, the line to repeat)"""
        L, st, s, status, v = self.lines, self.st, self.st["step"], r["status"], r.get("value"); first = self.lines.c["ask"][0][0]
        if status == "stop" and not BYE.search(text): status = "unclear"; r = {**r, "status": status}          # "staff behaviour" was once heard as "stop behavior", and ended a call
        if status == "stop" and isinstance(s, int) and s == self.order[-1]: status, v = "answered", "No" if len(text.split()) < 9 else text; r = {**r, "status": status}          # "no, I'm done" to the last question
        if status == "skip" and not SKIP.search(text): status = "unclear"; r = {**r, "status": status}
        if r.get("line") == "rude" and not SWEAR.search(text): r = {**r, "line": ""}
        if WHO.search(text) and (status == "question" or "?" in text and status != "answered"): r = {**r, "line": "q_who_sees_answers"}; status = "question"
        if status in ("question", "repeat", "unclear") and CONFUSED.search(text) and not str(r.get("line") or "").startswith("q_what_scale"): status = "explain"
        if status in ("repeat", "question", "explain"):          # nobody is kept at one question for ever
            at, n = st["here"]; st["here"] = (s, n + 1 if at == s else 1)
            if st["here"][1] > 4:
                if s in ("hello", "time"): return [(L.extra("later"), False)], "asked to call later", None
                if isinstance(s, int): st["passed"].append(s); p, e, c = self.go_on(); return [(L.extra("skip"), False)] + p, e, c
                r = {**r, "line": "", "say": "", "value": True}; status, v = "answered", True          # the details from the sheet stand
        if status == "explain":          # not the same words again: what is meant, in simpler words, then the clearer form of the question
            st["asides"] += 1; line = self.again_line(); own = usable(self.script, r.get("say"), r.get("show"), 24); mean = MEANING[self.script].get(s); told = f"meaning {s}"
            if r.get("line") == "q_what_scale_means": return [(L.saved("q_what_scale_means" if isinstance(s, int) and self.q[s]["kind"] == "rating" else "just_first_feeling"), False), (line, False)], None, line
            if mean and told not in st["used"]:          # the written one: always true, and saved after the first time
                st["used"] = st["used"] + [told]; self.mouth.plain[mean] = L.saved("just_first_feeling"); return [(mean, False), (line, False)], None, line
            return ([(own, True)] if own else [(L.saved("just_first_feeling"), False)]) + [(line, False)], None, line
        name = r.get("line"); asked = status == "question"; react = []
        if name in BANK[self.script] and (asked or not name.startswith("q_")) and (asked or name not in st["used"]): react = [(L.saved(name), False)]; st["used"] = st["used"] + [name]
        elif (own := usable(self.script, r.get("say"), r.get("show"), 18)) and (asked or st["fresh"] < NEW_REACTIONS and status == "answered"): react = [(own, True, *([L.extra("fallback")] if asked else []))]; st["fresh"] += not asked
        said = set(W.findall(text.lower()))
        for x in r.get("also") if isinstance(r.get("also"), list) else []:
            n = x.get("n") if isinstance(x, dict) else None
            if isinstance(s, int) and n in self.q and not (n in st["answers"] and said & CHANGE or n not in st["answers"] and self.q[n]["kind"] == "rating" and said & EVERY): continue          # a question that was never asked is not answered by a guess: only "five for everything", or a change to an earlier answer
            if n in self.q and n != s and (n in self.order if isinstance(s, int) else n < first and s in ("details", "fix")) and (y := coerce(self.q[n], x.get("value"))) is not None and (self.q[n]["kind"] != "rating" or said_number(y, text)): self.put(n, y, text)
        if r.get("harm") is True and L.base == "partner":
            if isinstance(s, int) and status == "answered" and (y := coerce(self.q[s], v)) is not None: self.put(s, y, text)
            for a in [st["answers"].get(s)] if isinstance(s, int) and s in st["answers"] else []: a["flag"] = True
            st["urgent"] = text; react = [(L.extra("urgent"), False)]
            if isinstance(s, int) and s not in st["answers"]: line = self.again_line(); return react + [(line, False)], None, line
        elif status == "stop": return [(L.extra("later" if s in ("hello", "time") else "stop"), False)], "stopped by the caller", None
        elif status == "repeat": st["asides"] += 1; return [(self.current, False)], None, self.current
        elif status == "question":
            line = self.again_line()
            return (react or [(L.extra("fallback"), False)]) + [(line, False)], None, line
        elif status == "skip" and isinstance(s, int): st["passed"].append(s); p, e, c = self.go_on(); return [(L.extra("skip"), False)] + p, e, c

        if s in ("hello", "time", "details", "fix"):
            if status in ("unclear", "skip") or not isinstance(v, bool):
                st["tries"] += 1
                if st["tries"] < 3: line = self.again_line(); return react + [(line, False)], None, line
                v = True
            st["tries"] = 0
            if s == "hello": 
                if not v: return [(L.extra("wrong_person"), False)], "wrong person", None
                st["step"] = "time"; line = L.opening(1); return [(line, False)], None, line
            if s == "time":
                if not v: return [(L.extra("later"), False)], "asked to call later", None
                st["step"] = "details"; line = L.opening(2); return [(line, False)], None, line
            fixed = [n for n in st["answers"] if n < first]
            if s == "details" and not v and not fixed: st["step"] = "fix"; line = L.extra("wrong"); return [(line, False)], None, line
            for n, x in L.sheet.items():
                if n not in st["answers"]: self.put(n, x, "", "sheet")
            p, e, c = self.go_on(); return react + p, e, c

        if s not in st["answers"]:
            y = coerce(self.q[s], v) if status == "answered" else None
            if y is not None and self.q[s]["kind"] == "rating" and not (r.get("sounds") or said_number(y, text)): y = None
            if y is None:
                st["tries"] += 1
                if st["tries"] >= 3: st["passed"].append(s); p, e, c = self.go_on(); return [(L.extra("skip"), False)] + p, e, c
                line = self.again_line(); return react + [(line, False)], None, line
            self.put(s, y, text)
        a = st["answers"][s]
        if s == 29 and L.base == "partner" and a["flag"]: st["urgent"] = text; react = [(L.extra("urgent"), False)]
        elif a["flag"]: react = [(L.fill(L.c["ack_for"][(28, "Thoda issue hai")]), False)]
        elif not react and self.q[s]["kind"] == "rating" and a["value"] <= 2: react = self.low()
        elif not react and self.q[s]["kind"] != "rating": react = [(L.acks()[st["ack"] % len(L.acks())], False)]; st["ack"] += 1
        p, e, c = self.go_on(); return react + p, e, c

    async def form_state(self): await self.send(t="form", answers=self.st["answers"], passed=self.st["passed"], step=self.st["step"])

    async def watch(self):
        """Silence, and calls that go on too long"""
        while not self.done.is_set():
            await asyncio.sleep(.5); now = time.perf_counter()
            if now - self.t0 > MAX_S + 60: self.finish("time limit")
            if now - self.t0 > MAX_S and not self.ended and not self.speaking: self.say([(self.lines.extra("stop"), False)], "time limit"); continue
            if self.speaking or self.talking or self.ended or self.turn_task and not self.turn_task.done() or now - self.idle < QUIET_S: continue
            self.silences += 1; self.stopped = 0.; self.undo = None
            if self.silences >= 3: self.say([(self.lines.extra("lost"), False)], "no answer")
            else: line = self.again_line(); self.say(([(self.lines.extra("hello"), False)] if self.silences == 2 else []) + [(line, False)], None, line)

    async def run(self):
        L = self.lines; [self.mouth.ready(x) for x in (L.all() if len(self.order) > 12 else [L.opening(0)]) if not self.mouth.is_saved(x)]; await self.send(t="ready", id=self.id); w = asyncio.create_task(self.watch())
        try:
            line = L.opening(0) if self.st["step"] == "hello" else L.ask(self.st["step"]); await self.mouth.sure(line, 8.); self.say([(line, False)], None, line)
            read = asyncio.create_task(self.read()); await asyncio.wait([read, asyncio.create_task(self.done.wait())], return_when=asyncio.FIRST_COMPLETED); read.cancel()
        finally:
            w.cancel(); self.line.close(); [t.cancel() for t in (self.turn_task, self.speak_task, *self.mouth.jobs.values()) if t and not t.done()]; self.finish("hung up")
            await asyncio.shield(self.save())

    async def read(self):
        async for m in self.ws:
            if m.type == aiohttp.WSMsgType.BINARY:
                try: await self.feed(m.data[:len(m.data) // 2 * 2]) if len(m.data) > 1 else None
                except (ValueError, IndexError) as e: log.warning("a piece of sound was dropped: %r", e)
            elif m.type == aiohttp.WSMsgType.TEXT:
                try: d = json.loads(m.data)
                except ValueError: continue
                if not isinstance(d, dict): continue
                if d.get("t") == "typed" and str(d.get("text") or "").strip() and not self.ended:          # the keyboard, if the microphone lets them down
                    if self.turn_task and not self.turn_task.done(): self.turn_task.cancel()
                    if self.speaking: await self.hush()
                    self.talking, self.good, self.undo = False, 0., None; self.begin = self.end = len(self.mic); self.idle = self.stopped = time.perf_counter(); self.turn_task = asyncio.create_task(self.turn(str(d["text"]).strip()[:300]))
                elif d.get("t") == "played": await self.played(d.get("seq"))
                elif d.get("t") == "hangup": return

    async def save(self):
        d = ROOT / "calls" / self.id; d.mkdir(parents=True, exist_ok=True); a = self.st["answers"]; qs = FORMS[self.form]["questions"]
        flags = [f'{self.q[n]["title"]} {x["value"]}. They said: {x["heard"]}' for n, x in sorted(a.items()) if x["flag"]] + ([f'URGENT. They said: {self.st["urgent"]}'] if self.st.get("urgent") else [])
        w = sorted(self.waits); mid = w[len(w) // 2] if w else None
        (d / "call.json").write_text(json.dumps(dict(form=self.form, script=self.script, ended=self.ended, answers=a, passed=self.st["passed"], flags=flags, turns=self.turns, events=self.events, wait_middle=mid, wait_longest=w[-1] if w else None, fresh_characters=self.mouth.fresh), ensure_ascii=False, indent=1))
        book(d / "answers.xlsx", {"Clients" if self.form == "client" else "Partners": [[q["title"] for q in qs] + ["Needs follow-up"], [a.get(q["n"], {}).get("value", "") for q in qs] + ["\n".join(flags) or "No"]]})
        sound = await asyncio.to_thread(self.mix, d / "recording.mp3")
        await self.send(t="over", id=self.id, why=self.ended, sound=sound, flags=flags)
        log.info("call %s: %s, %s answers, middle wait %s s, longest %s s, %s fresh characters", self.id, self.ended, len(a), mid, w[-1] if w else None, self.mouth.fresh)

    def mix(self, out):
        """Both voices in one file, ten seconds at a time: a long call must not fill the memory of a small server"""
        if not self.mic0 or not self.hers: return False
        t0 = min(self.mic0, self.hers[0][0]); mic = np.frombuffer(bytes(self.mic[:len(self.mic) // 2 * 2]), "<i2"); M = 16000
        start = (self.mic0 - t0) * M; hers = [(int((a - t0) * R), np.frombuffer(bytes(b[:len(b) // 2 * 2]), "<i2")) for a, b in self.hers]; n = int(max(start + len(mic), *[(i + len(x)) * M / R for i, x in hers])) + M
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(M), "-ac", "1", "-i", "-", "-b:a", "48k", "-compression_level", "9", str(out)], stdin=subprocess.PIPE)
        try:
            for k in range(0, n, 10 * M):
                y = np.zeros(min(10 * M, n - k), "f4"); i = int(start) - k; lo, hi = max(0, i), min(len(y), i + len(mic))
                if hi > lo: y[lo:hi] += mic[lo - i:hi - i]
                at = (np.arange(len(y)) + k) * (R / M)
                for i, x in hers:
                    if len(x) and i < at[-1] and i + len(x) > at[0]: y += np.interp(at - i, np.arange(len(x)), x, 0, 0).astype("f4")
                p.stdin.write(np.clip(y, -32000, 32000).astype("<i2").tobytes())
            p.stdin.close(); return p.wait(120) == 0
        except (OSError, subprocess.TimeoutExpired): p.kill(); return False


S = web.AppKey("state", dict)
def tidy(x): return "".join(x.split()).lower()   # phones add capitals and spaces
def needs_code(req):   # not on this computer itself; a tunnel such as ngrok always adds X-Forwarded-For
    here = req.remote in ("127.0.0.1", "::1") and req.host.rsplit(":", 1)[0] in ("localhost", "127.0.0.1") and not any(h in req.headers for h in ("X-Forwarded-For", "X-Forwarded-Host", "X-Forwarded-Proto", "Forwarded"))
    return bool(CODE) and not here
def allowed(req): return not needs_code(req) or hmac.compare_digest(tidy(req.query.get("code", "")).encode(), tidy(CODE).encode())


async def call(req):
    origin = req.headers.get("Origin")
    if origin and re.sub(r"^https?://", "", origin) != req.host: raise web.HTTPForbidden(text="Open the page from this server.")
    ws = web.WebSocketResponse(heartbeat=20, max_msg_size=1 << 20); await ws.prepare(req); st = req.app[S]
    why = "The access code is missing or not right. Reload the page, type the code and start again." if not allowed(req) else "All lines are busy. Try again in a minute." if st["calls"] >= MAX_CALLS else None
    if why: await ws.send_json({"t": "error", "message": why}); await ws.close(); return ws
    st["calls"] += 1
    try:
        d = await ws.receive_json(timeout=10); c = Call(ws, st["http"], d)
        await c.run()
    except (asyncio.TimeoutError, TypeError, ValueError, AttributeError, KeyError, IndexError) as e: log.warning("call not started or broken off: %r", e)
    finally:
        st["calls"] -= 1
        if not ws.closed: await ws.close()
    return ws


async def saved(req):
    f = ROOT / "calls" / req.match_info["id"] / req.match_info["file"]
    if not f.exists(): raise web.HTTPNotFound()
    return web.FileResponse(f)


async def index(req):
    public = {k: {"title": v["title"], "questions": v["questions"]} for k, v in FORMS.items()}; from calls import SHEET
    t = (ROOT / "web" / os.environ.get("PAGE", "live.html")).read_text().replace("/*FORMS*/", json.dumps(public, ensure_ascii=False).replace("</", "<\\/")).replace("/*SHEET*/", json.dumps(SHEET, ensure_ascii=False)).replace("/*CODE*/", "true" if needs_code(req) else "false")
    return web.Response(text=t, content_type="text/html", headers={"Cache-Control": "no-store"})


async def health(_): return web.Response(text="ok", headers={"Cache-Control": "no-store"})


async def stay_awake(http, url):
    """Render puts a free service to sleep after 15 minutes without a visitor. This visits its own public address every 10 minutes"""
    while True:
        await asyncio.sleep(600)
        try:
            async with http.get(url + "/health", timeout=aiohttp.ClientTimeout(total=30)) as r: log.info("ping: %s", r.status)
        except (aiohttp.ClientError, asyncio.TimeoutError) as e: log.warning("ping failed: %r", e)


async def _mark(): return web.FileResponse(ROOT / "web" / "aperture.png")


async def life(app):
    app[S].update(calls=0, http=aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=0, keepalive_timeout=300)))
    url = os.environ.get("PING") != "0" and os.environ.get("RENDER_EXTERNAL_URL"); ping = asyncio.create_task(stay_awake(app[S]["http"], url)) if url else None          # Render sets this itself
    yield
    if ping: ping.cancel()
    await app[S]["http"].close()


async def prepare():
    """Saves every fixed line that is missing, with its natural ending (record.py), and makes the faster copies"""
    from record import record
    sem = asyncio.Semaphore(4); before = spent(); failed = []
    async with aiohttp.ClientSession() as http:
        async def one(m, x):
            t = m._text(x); p = key("tts", t, *m.voice).with_suffix(".pcm")
            try:
                if not find(p).exists():
                    if CHOSEN == "clone": (await record(http, sem, t, m.voice)).replace(p)
                    else:
                        async with sem: await speak(http, t, *m.voice)
                async with sem: await m.clip(x)
            except Exception as e: failed.append((x[1], str(e)[:120] or type(e).__name__))
        todo = {m._text(x): (m, x) for f in SCRIPTS for m in [Mouth(http, f)] for x in Lines(f, {}).all() + (Lines(f, {}, True).all() if f == "partner" else [])}
        await asyncio.gather(*(one(*t) for t in todo.values()))
    print(len(todo) - len(failed), "of", len(todo), "lines are saved. This time:", spent() - before, "characters. Used in all:", spent(), "of", LIMIT)
    for x in failed: print("  not saved:", *x)


async def check():
    """Run this before a demo: does every service answer?"""
    async with aiohttp.ClientSession() as http:
        x = await speak(http, "Four overall.", *VOICE["client"]); pcm = (np.interp(np.arange(int(len(x) / 1.5)) * 1.5, np.arange(len(x)), x) * 32767).astype("<i2").tobytes()
        l = Line(http); l.open(0); l.audio(pcm + bytes(9600)); l.stop(); text = await l.text(0, 5.); l.close(); print("Hearing:      ", "BACKUP ONLY, the Mayna line failed" if text is None else "ok, Mayna", "| said: Four overall | heard:", text := text if text is not None else await hear(http, pcm, "client"))
        d, name = await think(http, SYSTEM, "Current question: 27. [rating] Overall satisfaction\nThey just said: " + text); print("Understanding:", "ok, DeepSeek" if name == "deepseek" else f"BACKUP, {name}", "| value:", d.get("value"))
        n = 0
        try:
            async for b in Mouth(http, "client").stream((t := f"Okay, it's {datetime.now():%M %S}.", t)): n += len(b)
        except RuntimeError as e: print(e)
        print("Live voice:   ", f"ok, {CHOSEN}" if n else "NO SOUND")
        need = [(m, x) for f in SCRIPTS for m in [Mouth(http, f)] for x in Lines(f, {}).all()]; missing = sum(not m.is_saved(x) for m, x in need); print("Saved lines:  ", f"all {len(need)} are ready. Inworld used: {spent()} of {LIMIT} characters" if not missing else f"{missing} of {len(need)} MISSING. Run: live.py prepare")


def make_app():
    app = web.Application(); app[S] = {}; app.cleanup_ctx.append(life)
    app.router.add_get("/", index); app.router.add_get("/health", health); app.router.add_get("/aperture.png", lambda _: _mark()); app.router.add_get("/call", call); app.router.add_get(r"/calls/{id:[0-9]{8}-[0-9]{6}-[0-9a-f]{12}}/{file:recording\.mp3|answers\.xlsx}", saved); return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s"); logging.getLogger("aiohttp.access").setLevel(logging.WARNING)
    if "prepare" in sys.argv: asyncio.run(prepare())
    elif "check" in sys.argv: asyncio.run(check())
    else: print(f"Open http://localhost:{PORT}"); web.run_app(make_app(), host=os.environ.get("HOST", "127.0.0.1"), port=PORT, print=None)
