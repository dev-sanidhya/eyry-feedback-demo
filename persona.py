"""The lines the live agent can say, with the caller's own details put in."""
import re
from datetime import datetime
from bank import BANK, PLAIN
from calls import CALLS, SHEET
from scripts_two import EXTRA_EN

SECTIONS = {"client": [range(10, 15), range(15, 21), range(21, 28), range(28, 33)], "partner": [range(9, 18), range(18, 23), range(23, 30), range(30, 35)]}
MONTHS = "January February March April May June July August September October November December".split()
HI_DAYS = "एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस".split()
RO_DAYS = "ek do teen chaar paanch chhah saat aath nau das gyarah barah terah chaudah pandrah solah satrah atharah unnees bees ikkees baees teis chaubees pachchees chhabbees sattaees atthaees untees tees iktees".split()
EN_DAYS = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth twenty-first twenty-second twenty-third twenty-fourth twenty-fifth twenty-sixth twenty-seventh twenty-eighth twenty-ninth thirtieth thirty-first".split()
ROLE_EN = {"Cook": "cook", "Cleaner": "cleaner", "Baby Sitter": "baby sitter", "All rounder": "all-rounder"}
ROLE_HI = {"Housekeeping / Cleaning": "housekeeping", "Cooking": "cooking", "Babysitter / Nanny": "babysitting", "Elder Care": "elder care", "Japa Proffesional": "japa care", "Driver": "driving", "Other": "घर"}
MAN = [("कर सकती हैं", "कर सकते हैं"), ("देंगी", "देंगे"), ("काम कर रही हैं", "काम कर रहे हैं"), ("चाहेंगी", "चाहेंगे"), ("feel करती हैं", "feel करते हैं"),
       ("kar sakti hain", "kar sakte hain"), ("dengi", "denge"), ("kaam kar rahi hain", "kaam kar rahe hain"), ("chahengi", "chahenge"), ("feel karti hain", "feel karte hain")]

EXTRA = {
    "client": {"wrong": "Sorry about that. Which detail should I correct?", "skip": "No problem, let's move on.", "hello": "Hello, can you hear me?", "later": "No problem at all. I'll let the Eyry team know this wasn't a good time. Thank you, bye!",
               "wrong_person": "Oh, sorry to bother you. I'll let the team know. Thank you, bye!", "stop": "Of course, we can stop here. I've saved what you told me. Thank you, bye!", "lost": "I can't hear you, so I'll end the call here. Thank you, bye!", "again": "Sorry, I missed that.",
               "close": "That's everything. Thank you so much for your time. I've noted it all for the Eyry team. Have a good day!", "urgent": "", "fallback": "That's a good question. I'll note it for the Eyry team."},
    "partner": {"wrong": ("माफ़ कीजिए। कौन सी detail ठीक करनी है?", "Maaf kijiye. Kaun si detail theek karni hai?"), "skip": ("कोई बात नहीं, आगे बढ़ते हैं।", "Koi baat nahi, aage badhte hain."), "hello": ("Hello, क्या आपको मेरी आवाज़ आ रही है?", "Hello, kya aapko meri aawaaz aa rahi hai?"),
                "later": ("कोई बात नहीं। मैं team को बता दूँगी कि अभी सही समय नहीं था। शुक्रिया, नमस्ते!", "Koi baat nahi. Main team ko bata doongi ki abhi sahi samay nahi tha. Shukriya, namaste!"), "wrong_person": ("ओह, माफ़ कीजिए। मैं team को बता दूँगी। शुक्रिया, नमस्ते!", "Oh, maaf kijiye. Main team ko bata doongi. Shukriya, namaste!"),
                "stop": ("जी, यहीं रुकते हैं। आपने जो बताया, मैंने लिख लिया है। शुक्रिया, नमस्ते!", "Ji, yahin rukte hain. Aapne jo bataya, maine likh liya hai. Shukriya, namaste!"), "lost": ("आपकी आवाज़ नहीं आ रही, इसलिए मैं call यहीं रखती हूँ। शुक्रिया, नमस्ते!", "Aapki aawaaz nahi aa rahi, isliye main call yahin rakhti hoon. Shukriya, namaste!"), "again": ("माफ़ कीजिए, ठीक से सुनाई नहीं दिया।", "Maaf kijiye, theek se sunai nahi diya."),
                "close": ("बस, इतना ही था। आपके समय के लिए बहुत शुक्रिया। मैंने सब team के लिए लिख लिया है। आपका दिन अच्छा रहे!", "Bas, itna hi tha. Aapke samay ke liye bahut shukriya. Maine sab team ke liye likh liya hai. Aapka din achha rahe!"),
                "urgent": ("मुझे यह सुनकर बहुत बुरा लगा। अगर आप अभी ख़तरे में हैं, तो एक सौ बारह पर call कीजिए। मैं यह बात team के लिए ज़रूरी लिख रही हूँ।", "Mujhe yeh sunkar bahut bura laga. Agar aap abhi khatre mein hain, toh 112 par call kijiye. Main yeh baat team ke liye zaroori likh rahi hoon."),
                "fallback": ("अच्छा सवाल है। मैं यह team के लिए लिख लेती हूँ।", "Achha sawaal hai. Main yeh team ke liye likh leti hoon.")},
}


EXTRA["client_hi"] = {**EXTRA["partner"], "urgent": ""}; EXTRA["partner_en"] = {**EXTRA["client"], **EXTRA_EN}


def pair(x): return x if isinstance(x, tuple) else (x, x)


class Lines:
    def __init__(self, form: str, sheet: dict, man=False):
        self.base = form.split("_")[0]          # which form it fills. form also says the language: client, client_hi, partner, partner_en
        self.form, self.c, self.sheet, self.man = form, CALLS[form], {**SHEET[form], **{k: v for k, v in sheet.items() if v}}, man
        s, d = self.sheet, SHEET[form]; first = lambda n: n.split()[0]
        try: day = datetime.strptime(s[8 if self.base == "client" else 7], "%d/%m/%Y")
        except ValueError: day = datetime.strptime(d[8 if self.base == "client" else 7], "%d/%m/%Y")
        if form == "client":
            swap = [("Rohan Mehta", s[1], s[1]), ("Rohan", first(s[1]), first(s[1])), ("Sunita Devi", s[6], s[6]), ("Sunita", first(s[6]), first(s[6])), ("Puja", s[9], s[9]), ("Gurugram", s[3].replace("Gaziyabad", "Ghaziabad"), ""),
                    ("a full-time cook", f"a {'full' if s[5].startswith('Full') else 'part'}-time {ROLE_EN.get(s[4], s[4])}", ""), ("second of November", f"{EN_DAYS[day.day - 1]} of {MONTHS[day.month - 1]}", "")]
            self.swap = [(a, b, a, b) for a, b, _ in swap]
        elif form == "client_hi":
            same = lambda n, hi: hi if s[n] == d[n] else s[n]; how = f"{'full' if s[5].startswith('Full') else 'part'}-time {ROLE_EN.get(s[4], s[4])}"; city = s[3].replace("Gaziyabad", "Ghaziabad")
            self.swap = [("रोहन मेहता", same(1, "रोहन मेहता"), "Rohan Mehta", s[1]), ("सुनीता देवी", same(6, "सुनीता देवी"), "Sunita Devi", s[6]), ("पूजा", same(9, "पूजा"), "Puja", s[9]), ("गुरुग्राम", same(3, "गुरुग्राम"), "Gurugram", city), ("full-time cook", how, "full-time cook", how),
                         ("दो नवंबर", HI_DAYS[day.day - 1] + " " + ("नवंबर" if day.month == 11 else MONTHS[day.month - 1]), "do November", f"{RO_DAYS[day.day - 1]} {MONTHS[day.month - 1]}")]
        elif form == "partner_en":
            work = ROLE_HI.get(s[6], s[6]).replace("घर", "home help"); swap = [("Rekha Kumari", s[1]), ("Ranchi, Jharkhand", s[3]), ("Kavita Arora", s[4]), ("housekeeping", work), ("Sapna", s[8]), ("fifth of October", f"{EN_DAYS[day.day - 1]} of {MONTHS[day.month - 1]}")]
            self.swap = [(a, b, a, b) for a, b in swap]
        else:
            same = lambda n, hi: hi if s[n] == d[n] else s[n]
            self.swap = [("रेखा कुमारी", same(1, "रेखा कुमारी"), "Rekha Kumari", s[1]), ("रेखा", "रेखा" if s[1] == d[1] else first(s[1]), "Rekha", first(s[1])), ("राँची, झारखंड", same(3, "राँची, झारखंड"), "Ranchi, Jharkhand", s[3]),
                         ("कविता अरोड़ा", same(4, "कविता अरोड़ा"), "Kavita Arora", s[4]), ("housekeeping", ROLE_HI.get(s[6], s[6]), "housekeeping", ROLE_HI.get(s[6], s[6]).replace("घर", "ghar")), ("सपना", same(8, "सपना"), "Sapna", s[8]),
                         ("पाँच अक्टूबर", HI_DAYS[day.day - 1] + " " + ("अक्टूबर" if day.month == 10 else MONTHS[day.month - 1]), "paanch October", f"{RO_DAYS[day.day - 1]} {MONTHS[day.month - 1]}")]

    def fill(self, line):
        """(spoken, shown), with this person's details. All swaps happen in one pass, so a new name is never swapped again"""
        out = []
        for i, t in enumerate(pair(line)):
            table = {x[2 * i]: x[2 * i + 1] for x in self.swap}
            t = re.sub("|".join(re.escape(k) for k in sorted(table, key=len, reverse=True)), lambda m: table[m[0]], t)
            if self.man and self.form == "partner":
                for a, b in MAN: t = t.replace(a, b)
            out.append(t)
        return tuple(out)

    def saved(self, name): return self.fill(BANK[self.form][name])
    def plain(self):
        """Each line with names in it, and the saved line to use if that one cannot be spoken"""
        P = PLAIN[self.form]; return {(self.opening(("hello", "time", "details").index(k)) if isinstance(k, str) else self.ask(k)): pair(v) for k, v in P.items()}

    def opening(self, i): return self.fill(self.c["open"][i][0])
    def extra(self, k): return self.fill(EXTRA[self.form][k])
    def ask(self, n, again=False): q = next(q for q in self.c["ask"] if q[0] == n); return self.fill(q[2 if again else 1])
    def acks(self): return [self.fill(a) for a in self.c["acks"]]

    def all(self):
        """Everything that is known before the call, the soonest needed first"""
        L = [self.opening(i) for i in range(3)] + self.acks()
        for q in self.c["ask"]: L += [self.ask(q[0]), self.ask(q[0], True)]
        return list(dict.fromkeys(L + list(self.plain().values()) + [self.saved(k) for k in BANK[self.form]] + [self.fill(self.c["faq"]["confidential"]), self.fill(self.c["sorry"])] + ([self.fill(self.c["ack_for"][(28, "Thoda issue hai")])] if self.base == "partner" else []) + [self.extra(k) for k in EXTRA[self.form] if EXTRA[self.form][k]]))
