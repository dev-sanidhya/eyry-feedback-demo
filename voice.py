"""Speech and understanding for the feedback calls. Keys come from the environment, see agent/config.py."""
import asyncio, base64, hashlib, io, json, os, wave
from pathlib import Path
import aiohttp
import numpy as np
from scipy.signal import butter, sosfilt, resample_poly

ROOT = Path(__file__).resolve().parent
from agent import config as C

R = 24000
CACHE = ROOT / "cache"; CACHE.mkdir(exist_ok=True)
LINES = ROOT / "lines"          # her saved lines, kept in the repository (bundle.py puts them there)


def find(p: Path) -> Path: return p if p.exists() or not (q := LINES / p.name).exists() else q


def key(*parts) -> Path:
    return CACHE / hashlib.sha1(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:20]


LIMIT = int(C.env("INWORLD_LIMIT", "24700"))          # characters. The new account's $0.50 buys about 25,000: stop before it is empty
SPENT = ROOT / "cache" / "spent.json"


def spent() -> int: return json.loads(SPENT.read_text())["characters"] if SPENT.exists() else int(os.environ.get("INWORLD_SPENT", "0"))
def spend(text: str):
    """Counts every character sent to Inworld, and refuses when the limit is reached"""
    if spent() + len(text) > LIMIT: raise RuntimeError(f"Voice: the limit of {LIMIT} characters is reached")
    SPENT.write_text(json.dumps({"characters": spent() + len(text)}))


def request(text: str, voice: str, lang: str, pace: float, stream=False) -> tuple[str, dict]:
    """clone:<name> is the cloned voice of that name, whatever its ID in the present account, so saved lines stay valid when the account changes"""
    if voice.startswith("clone:"): voice = os.environ.get("INWORLD_VOICE") or json.loads((ROOT.parent / "moneystar-voice-clone/voices/clones.json").read_text())["voices"][voice[6:]]["inworld"]
    return C.INWORLD_HTTP + "/tts/v1/voice" + (":stream" if stream else ""), dict(headers={"Authorization": f"Basic {C.INWORLD_KEY}"}, json={"text": text, "voiceId": voice, "modelId": C.INWORLD_MODEL, "language": lang,
        "audioConfig": {"audioEncoding": "PCM" if stream else "LINEAR16", "sampleRateHertz": R, "speakingRate": pace}})


async def speak(http, text: str, voice: str, lang: str, pace: float) -> np.ndarray:
    """One line as sound. Saved, so a second run costs nothing."""
    p = find(key("tts", text, voice, lang, pace).with_suffix(".pcm"))
    if not p.exists():
        spend(text); url, how = request(text, voice, lang, pace)
        for n in range(4):
            async with http.post(url, **how) as r:
                if r.status == 200:
                    b = base64.b64decode((await r.json())["audioContent"])
                    if len(b) > 2000: break
                    err = "no sound came back"
                else: err = f"{r.status} {(await r.text())[:200]}"
                if r.status in (401, 402, 403): raise RuntimeError("Voice: " + err)          # asking again will not help
            await asyncio.sleep(1 + 2 * n)
        else: raise RuntimeError("Voice: " + err)
        if b[:4] == b"RIFF":
            with wave.open(io.BytesIO(b)) as w: b = w.readframes(w.getnframes())
        p.write_bytes(b[:len(b) // 2 * 2])
    x = np.frombuffer(p.read_bytes(), "<i2") / 32768
    loud = np.flatnonzero(np.abs(x) > .008)
    return x[max(0, loud[0] - 600): loud[-1] + 1800] if len(loud) else x


def phone(x: np.ndarray) -> np.ndarray:
    """The caller's side as a phone line carries it: 8 kHz, 300 to 3400 Hz"""
    y = resample_poly(x, 1, 3)
    y = sosfilt(butter(4, [300, 3400], "bandpass", fs=8000, output="sos"), y)
    return resample_poly(y, 3, 1)


async def hear(http, x: np.ndarray, lang: str, mode: str) -> str:
    """What was said, from the sound alone"""
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    p = key("stt", hashlib.sha1(pcm).hexdigest(), lang, mode).with_suffix(".txt")
    if p.exists(): return p.read_text()
    f = io.BytesIO()
    with wave.open(f, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes(pcm)
    for n in range(4):
        d = aiohttp.FormData()
        for k, v in dict(model="saaras:v4", mode=mode, language_code=lang).items(): d.add_field(k, v)
        d.add_field("file", f.getvalue(), filename="a.wav", content_type="audio/wav")
        async with http.post(C.SARVAM_HTTP + "/speech-to-text", data=d, headers={"api-subscription-key": C.SARVAM_KEY}) as r:
            t = await r.text()
            if r.status == 200: out = json.loads(t)["transcript"].strip(); p.write_text(out); return out
        await asyncio.sleep(1 + 2 * n)
    raise RuntimeError(f"Listening: {r.status} {t[:200]}")


async def think(http, system: str, user: str) -> dict:
    """Ask the first model that answers, in the MoneyStar order"""
    p = key("llm", system, user).with_suffix(".json")
    if p.exists(): return json.loads(p.read_text())
    errs = []
    for n in range(3):
        for m in C.SPEAKERS:
            if not m["key"]: continue
            body = {"model": m["model"], "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], **{k: v for k, v in m["extra"].items() if v is not None}}
            try:
                async with http.post(m["url"], json=body, headers={"Authorization": f"Bearer {m['key']}"}, timeout=aiohttp.ClientTimeout(total=20)) as r:
                    t = await r.text()
                    if r.status == 200:
                        out = json.loads(json.loads(t)["choices"][0]["message"]["content"]); out["_model"] = m["name"]
                        p.write_text(json.dumps(out, ensure_ascii=False)); return out
                    errs.append(f"{m['name']} {r.status}")
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError) as e: errs.append(f"{m['name']} {type(e).__name__}")
        await asyncio.sleep(3)
    raise RuntimeError("No model answered: " + ", ".join(errs))
