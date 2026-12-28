# ÉyRy feedback calls - live demo

A person talks to the agent in the browser and the ÉyRy form fills as they answer. Two forms: clients in English, partners in Hinglish.

    .venv/bin/python live.py            # then open http://localhost:8090 in Chrome

**Before every demo:** `.venv/bin/python live.py check` says whether each service answers, or only its backup.

Fresh setup: `uv venv -p 3.13 .venv && uv pip install -p .venv/bin/python -r requirements.txt`, then `.venv/bin/python live.py prepare` (about 11,000 characters of Inworld credit, once). Keys and the echo filter come from `../moneystar-voice-clone`, which must sit next to this folder.

## The three layers

1. **Hearing:** Plivo Mayna, on one line kept open for the whole call (it bills every connected second). If the line fails: Sarvam saaras:v4 when it has credit, Groq Whisper (free: two models, each 10 requests a minute and 100 a day), Mayna one answer at a time, then Gemini.
2. **Understanding:** plain answers ("five", "chaar doongi", "haan") are read by rules, free. The rest goes to DeepSeek when Sarvam has credit, else Qwen, Gemini and Groq. If no model answers, simple rules take over. The model only proposes: `coerce()` in `live.py` lets in nothing the form does not allow.
3. **Voice:** the cloned voice of the MoneyStar agent (`voice2`) on Inworld. All 228 fixed lines, reactions and common answers are saved on disk, so an ordinary call spends nothing. Only new names on the call sheet and questions with no saved answer are spoken live. If live speech fails, a saved line without names is played and the call goes on.

**Tone.** Sanidhya's rule: flat and natural, like greeting number 2 of the MoneyStar agent. Short lines are therefore spoken without commas, running on into a few more words that are cut off (`flat.py`). `tone.py` measures how sung a line is, `check_lines.py` listens for wrong words, `check_lines.py fix` makes bad ones again.

**Spending limit.** `INWORLD_LIMIT` (23,000 characters, under the $0.50 of the account) stops live speech before the credit is gone. The count is in `cache/spent.json`: delete that file when a new account is used. `VOICE=stock` uses Inworld's own voices.

## What it handles

Interruptions, pauses in the middle of a sentence, "say that again", "skip this", "I have to go", changed answers, several answers at once ("five for everything"), wrong details from the sheet, questions ("are you a real person?", "will you tell madam?"), silence. Late salary, disrespect and unsafe work are marked "Needs follow-up". If someone is in danger the agent gives the number 112.

## Files

- `calls.py`: questions, dummy sheet and test customers. `persona.py`: the same lines with the caller's own details, and the lines for difficult moments.
- `live.py`: server and call. `web/live.html`: the page. `voice.py`: saved speech.
- `calls/<id>/`: recording, answers in Excel and transcript of each call. Never committed. They hold a real person's voice: delete them when they are not needed.
- `test_hearing.py`: ratings in many wordings, short words after a long quiet, a recogniser that does not answer. Free. `test_offline.py`: difficult callers and outages. Free.
- `test_live.py`: 18 spoken test conversations side by side; `test_live.py full` runs two whole calls. Both use credit: a full round of tests is roughly 10 calls' worth of Sarvam. `only=echo` or `only=cuts` runs just those.
- `ÉyRy feedback demo.html`: the older recorded demo (`build.py`, `make_page.py`, `check.py`, `check_more.py`). Kept as a backup.

Settings: `PORT`, `HOST`, `MAX_CALLS` (3), `DEMO_CODE` (asks for an access code, except on this Mac at localhost; always set it if the page is put online).

Not built: a phone line, sending answers to Google Forms.

## On Render
`render.yaml` and `Dockerfile` set it up: New > Blueprint > this repository, then type in the keys (`PLIVO_AUTH_ID`, `PLIVO_AUTH_TOKEN`, `INWORLD_API_KEY`, `INWORLD_VOICE`, `GROQ_API_KEY`, `GEMINI_API_KEY`, `SARVAM_API_KEY`). They are never kept in the code.
The free plan sleeps after 15 quiet minutes and takes about a minute to wake. The demo visits its own `/health` address every 10 minutes, so it stays awake. That uses 24 of the workspace's 750 free hours a day; `PING=0` turns it off. Free plan: 512 MB and a tenth of a processor, so 3 calls at once at most. Recordings and answers on Render are lost whenever it restarts: download the Excel file after the call.
Her saved lines are in `lines/`. After adding or changing lines: `live.py prepare`, then `bundle.py`.
