"""Makes index.html and the two Excel files from results.json"""
import re, base64, json
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pathlib import Path
from calls import SHEET
ROOT = Path(__file__).resolve().parent
FORMS = json.loads((ROOT / "forms.json").read_text())


def book(path, sheets):
    wb = Workbook(); wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(name); [ws.append([re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", v) if isinstance(v, str) else v for v in r]) for r in rows]; ws.freeze_panes = "A2"
        for i, c in enumerate(ws[1], 1): c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="121212"); ws.column_dimensions[get_column_letter(i)].width = 26
        for r in ws.iter_rows():
            for c in r:
                c.alignment = Alignment(wrap_text=True, vertical="top")
                if c.data_type == "f": c.data_type = "s"          # "=..." said or typed by a caller stays text
    wb.save(path)


if __name__ == "__main__":
    res = json.loads((ROOT / "results.json").read_text())
    data = {k: {**v, "questions": FORMS[k]["questions"], "audio": "data:audio/mpeg;base64," + base64.b64encode((ROOT / f"recordings/{k}-call.mp3").read_bytes()).decode()} for k, v in res.items()}
    (ROOT / "ÉyRy feedback demo.html").write_text((ROOT / "web/template.html").read_text().replace("/*DATA*/", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))

    titles = lambda k: [q["title"] for q in FORMS[k]["questions"]]
    def filled(k):
        a = res[k]["answers"]; flags = [f"{FORMS[k]['questions'][int(n) - 1]['title']} {x['value']}. They said: {x['heard']}" for n, x in a.items() if x.get("flag")]
        return [titles(k) + ["Needs follow-up"], [a[str(n + 1)]["value"] for n in range(len(titles(k)))] + ["\n".join(flags) or "No"]]
    names = {"client": "Clients", "partner": "Partners"}
    book(ROOT / "Filled feedback (test calls).xlsx", {names[k]: filled(k) for k in names})
    book(ROOT / "Dummy call sheet.xlsx", {names[k]: [[titles(k)[n - 1] for n in SHEET[k]], list(SHEET[k].values())] for k in names})
    print("ÉyRy feedback demo.html and two Excel files saved")
