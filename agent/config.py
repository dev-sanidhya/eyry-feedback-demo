"""Keys and addresses. Keys come from the environment (Render) or from a .env file, never from the code."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env"); load_dotenv(ROOT.parent / "moneystar-voice-clone" / ".env")          # on this Mac the keys are kept in the MoneyStar project
env = os.environ.get
PLIVO_ID, PLIVO_TOKEN = env("PLIVO_AUTH_ID", ""), env("PLIVO_AUTH_TOKEN", "")
PLIVO_WS = env("PLIVO_WS", "wss://api.plivo.com/v1/Account")
INWORLD_KEY, INWORLD_HTTP, INWORLD_MODEL = env("INWORLD_API_KEY", ""), env("INWORLD_HTTP", "https://api.inworld.ai"), env("INWORLD_MODEL", "inworld-tts-2")
SARVAM_KEY, SARVAM_HTTP = env("SARVAM_API_KEY", ""), env("SARVAM_HTTP", "https://api.sarvam.ai")
GROQ_KEY, GEMINI_KEY = env("GROQ_API_KEY", ""), env("GEMINI_API_KEY", "")
JSON, GROQ, GEMINI = {"type": "json_object"}, "https://api.groq.com/openai/v1/chat/completions", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
LLMS = [
    dict(name="deepseek", key=SARVAM_KEY, url="https://api.sarvam.ai/v2/chat/completions", model="deepseekv4.1-flash-1017", extra={"reasoning_effort": "none", "max_tokens": 450, "temperature": 0, "response_format": JSON}),
    dict(name="groq", key=GROQ_KEY, url=GROQ, model="openai/gpt-oss-20b", extra={"reasoning_effort": "low", "max_completion_tokens": 450, "temperature": 0, "response_format": JSON}),
    dict(name="groq2", key=GROQ_KEY, url=GROQ, model="openai/gpt-oss-120b", extra={"reasoning_effort": "low", "max_completion_tokens": 450, "temperature": 0, "response_format": JSON}),
    dict(name="qwen", key=GROQ_KEY, url=GROQ, model="qwen/qwen3.8-27b", extra={"max_completion_tokens": 700, "temperature": 0, "response_format": JSON}),
    dict(name="gemini2", key=GEMINI_KEY, url=GEMINI, model="gemini-3.1-flash-lite", extra={"reasoning_effort": "minimal", "max_tokens": 700, "temperature": 0, "response_format": JSON}),
    dict(name="gemini", key=GEMINI_KEY, url=GEMINI, model="gemini-3.5-flash-lite", extra={"reasoning_effort": "minimal", "max_tokens": 400, "temperature": 0, "response_format": JSON}),
]
SPEAKERS = [m for n in ("deepseek", "qwen", "groq2", "groq", "gemini2", "gemini") for m in LLMS if m["name"] == n]
