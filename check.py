"""Compares every captured answer with the right one, and lists what was heard."""
import json
from build import ROOT, FORMS
from calls import CALLS, SHEET
res, bad = json.loads((ROOT / "results.json").read_text()), 0
for name, c in CALLS.items():
    a, exact, free = res[name]["answers"], 0, []
    for n, v in SHEET[name].items(): bad += a[str(n)]["value"] != v
    for n, _, _, _, want in c["ask"]:
        got = a.get(str(n), {}).get("value"); kind = FORMS[name]["questions"][n - 1]["kind"]
        if kind == "text": free.append((n, got, want)); bad += not got
        elif got == want: exact += 1
        else: bad += 1; print("WRONG", name, n, "got", got, "| want", want, "| heard", a.get(str(n), {}).get("heard"))
    print(f"{name}: {len(a)}/{len(FORMS[name]['questions'])} filled, {exact}/{len(c['ask']) - len(free)} choices and ratings right. Written answers to read:")
    for n, g, w in free: print(f"   {n}. {g}\n      meant: {w}")
print("Problems:", bad); raise SystemExit(bad > 0)
