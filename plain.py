"""Short, ordinary answers that need no model: the choices in everyday words, yes and no, "hello?", "say that again". Free, instant, and they work when every model is down.
Anything with a "but", a "not", two different choices or more than a few words is left to the model."""
import re

W = re.compile(r"[\w'\u0900-\u0963\u0966-\u097F]+")
YES = set("yes yeah yep yup ya sure absolutely haan ha han haanji ji bilkul हाँ हां हा जी हांजी हाँजी बिल्कुल बिलकुल जरूर ज़रूर zaroor".split())
NO = set("no nope nah nahi nahin नहीं नही".split())
FILL = set("थी था थे है हैं हो हूँ हूं hai tha thi the hain ho sir madam ma'am maam please it was is i think so was were he she they their a an the very just and um uh umm hmm हम्म अः तो toh to मतलब ओके okay ok well really".split())
SWEAR = re.compile(r"\b(fuck\w*|shit|bastard|idiot|stupid|bloody|bitch|shut up|asshole|chutiy\w*|madarch\w*|behenc\w*|bhench\w*|gandu|harami|saala|kutt\w*|bakwas|bakwaas)\b|चुतिय|चूतिय|मादर|बहनच|भेनच|गांडू|हरामी|साला|कुत्त|बकवास|बेवकूफ|पागल", re.I)
BYE = re.compile(r"\b(bye|goodbye|hang up|cut the call|end (the|this) call|stop (the|this) call|stop (it|here|now|calling)|(have|need|got) to (go|leave|run)|gotta go|call (me )?(back )?later|not (a )?(good|right) time|not now|i'?m busy|am busy|i'?m driving|no time|don'?t (want|wish) to (talk|continue|answer)|not interested|i'?m done|leave me alone|baad mein|baad me|abhi nahi|time nahi|rakhti hoon|rakhta hoon|rakh raha|rakh rahi|phone rakh\w*|call rakh\w*|band kar\w*|jaana hai|jana hai|busy hoon)\b|बाद में|बाद मे|अभी नहीं|टाइम नहीं|time नहीं|समय नहीं|रखती हूँ|रखता हूँ|रखती हूं|रखता हूं|रख रहा|रख रही|फ़ोन रख|फोन रख|call रख|बंद कर|बन्द कर|जाना है|busy हूँ|busy हूं|बिज़ी|बिजी|बाय|नहीं करनी बात|बात नहीं करनी", re.I)
LEAVE = re.compile(r"\b(bye|goodbye|hang up|cut the call|(end|stop) (the|this) call|(i )?(have|need|got) to go|gotta go|call me (back )?later|(phone|call) rakh\w*)\b|(फ़ोन|फोन|call) रख|मुझे जाना है", re.I)          # clear enough to end the call without asking the model
REFUSE = r"(नहीं|नही) (दूँगा|दूंगा|दूँगी|दूंगी|देना|देनी|बताऊँगा|बताऊंगा|बताऊँगी|बताऊंगी|बताना|बोलूँगा|बोलूंगा)|\b(nahi|nahin) (doonga|dunga|doongi|dungi|dena|bataunga|bataungi|batana)\b|\b(won'?t|will not|refuse to|not going to) (say|answer|tell|give|rate)\b"
SKIP = re.compile(REFUSE + r"|\b(skip|pass|next|don'?t know|do not know|no idea|not sure|can'?t say|cannot say|no comment|rather not|prefer not|don'?t want to (say|answer)|don'?t remember|can'?t remember|pata nahi|nahi pata|malum nahi|maloom nahi|yaad nahi|chhod\w*|chod\w* (do|dijiye)|rehne do|aage bad\w*|aage badh\w*)\b|पता नहीं|नहीं पता|मालूम नहीं|याद नहीं|छोड़|छोड|रहने दो|रहने दीजिए|आगे बढ़|नहीं बताना|skip|next", re.I)
AGAIN = re.compile(r"^(hello+|helo|hallo|हेलो|हैलो|हलो|pardon|sorry|what|kya|क्या|huh|excuse me|come again|(can|could|will|would) you (please )?(repeat|say).*|(please )?(repeat|say (it|that) again).*|say again|i (can'?t|cannot|could ?n'?t|didn'?t|did not) hear.*|.*(दोबारा|दुबारा|फिर से|phir se|dobara|dubara|repeat).*|.*(सुनाई नहीं|sunai nahi|आवाज़ नहीं|आवाज नहीं|awaaz nahi).*|(kya|क्या) (bola|kaha|बोला|कहा).*)$", re.I)
SCALE = re.compile(r"(?<!\S)(एक|1|१|one|ek|वन) (से|se|to) (पाँच|पांच|5|५|five|paanch|panch|फाइव)( (के|ke) (बीच|beech))?( (में|मे|mein|me|तक|tak))?(?!\S)|(?<!\S)(5|५|five|पाँच|पांच|paanch|panch|फाइव) (में|मे|mein|me) (से|se)(?!\S)|(?<!\S)(out of|आउट ऑफ|आउट आफ|ऑउट ऑफ) (5|५|five|फाइव|पाँच|पांच)(?!\S)|/ ?5(?!\d)|(on )?a scale", re.I)          # the scale itself, not the answer: "5 में से 4" is a four
STAR = r"(?:stars?|rating|marks?|numbers?|points?|स्टार्?स?|रेटिंग|नंबर|नम्बर|मार्क्स?|अंक)"
FULL = re.compile(r"(?<!\S)(?:full|फुल|पूरे|पूरी|पूरा|poore|poori|pure) (?:के के )?" + STAR + r"(?!\S)|(?<!\S)(?:highest|maximum|top) " + STAR + r"(?!\S)", re.I)
GIVE = re.compile(r"(?<!\S)(?:दूँगा|दूंगा|दूँगी|दूंगी|दूं|दूँ|दे|दो|देना|देती|देता|देंगे|दीजिए|दीजिये|लिखिए|लिखिये|लिख|लिखो|doonga|dunga|doongi|dungi|dena|deti|deta|dijiye|likho|likhiye|give|giving|rate)(?!\S)", re.I)          # a longer sentence that plainly gives a rating
SOUNDS = {"for": 4, "fore": 4, "फोर": 4, "फ़ोर": 4, "won": 1, "wan": 1, "वन": 1, "too": 2, "to": 2, "टू": 2, "tree": 3, "थ्री": 3, "थ्रि": 3, "फाइव": 5, "फ़ाइव": 5, "फाईव": 5, "paach": 5, "panj": 5, "chaar": 4, "चाार": 4}          # how a lone number is sometimes written down
UNITS = re.compile(r"\b(days?|weeks?|months?|years?|hours?|minutes?|times?|percent|people|person|din|mahine|mahina|hafte|saal|log|baar|or|out|not|but|half|point|between|this|that|which|no|than|less|more|seconds?|sec|rupees?|baat|aur|thousand)\b|मिनट|सेकंड|सेकेंड|घंट|रुप|हज़ार|हजार|दिन|महीन|हफ़्त|हफ्त|साल|लोग|बार|(?<!\S)(या|पर)(?!\S)|नहीं|नही|लेकिन|मगर|साढ़े|डेढ़|ढाई|कम|ज़्यादा|ज्यादा", re.I)
VAGUE = set("good great nice fine excellent amazing perfect average bad poor okay ok satisfied quite happy decent superb best worst achha acha accha achhi theek thik badhiya kharab sahi अच्छा अच्छी अच्छे ठीक बढ़िया बढिया ख़राब खराब सही बहुत bahut ठीक-ठाक normal मस्त".split())

GOOD, LITTLE = r"good|achh?a|achhi|accha|अच्छ|बढ़िया|बढिया", r"little|thoda|thodi|थोड़|थोड"
# (form, question): one pattern for each option, in the order of the form. None: this option is left to the model
CHOICE = {
    ("client", 10): [r"perfect|poori tarah|completely|पूरी तरह", r"mostly|ज़्यादातर|ज्यादातर", r"partial|partly|party satisfied|" + LITTLE, r"(?!)"],
    ("client", 12): [r"complete|fully|poori|पूरी तरह|पूरी", r"mostly|ज़्यादातर|ज्यादातर", r"partial|partly|" + LITTLE, r"not at all|bilkul nahi|बिल्कुल नहीं|बिलकुल नहीं"],
    ("client", 16): [r"extreme|bahut achh?a|bahut accha|बहुत अच्छ|excellent|great", r"(?<!bahut )(?<!बहुत )(?<!very )(" + GOOD + ")", r"average|ठीक-ठाक|theek thaak", r"poor|bad|kharab|ख़राब|खराब"],
    ("client", 17): [r"complete|fully|poori|पूरी", r"mostly|ज़्यादातर|ज्यादातर", r"partial|partly|" + LITTLE, r"(?!)"],
    ("client", 19): [r"regularly|always|hamesha|हमेशा", r"sometimes|kabhi[- ]kabhi|कभी[- ]?कभी", r"rarely|bahut kam|बहुत कम", r"never|kabhi nahi|कभी नहीं"],
    ("client", 20): [r"definitely", r"(?!)", r"maybe|may be|shayad|शायद"],
    ("client", 28): [r"definitely|zaroor|ज़रूर|जरूर|bilkul|बिल्कुल|बिलकुल", r"probably", r"maybe|may be|shayad|शायद", r"(?!)"],
    ("client", 29): [r"definitely|zaroor|ज़रूर|जरूर", r"(?!)", r"maybe|may be|shayad|शायद"],
    ("client", 30): [r"candidate|quality|क्वालिटी", r"fast|quick|jaldi|जल्दी|speed", r"communication", r"pric|paise|पैसे|cost", r"verif", r"option", r"\brm\b|relationship|manager", r"website|app\b", r"training", None],
    ("partner", 13): [r"bahut|बहुत|very", r"theek|thik|ठीक|okay|\bok\b", r"kam mila|कम|less|" + LITTLE, r"none|nahi mila|नहीं मिला"],
    ("partner", 14): [r"bahut kuch|बहुत कुछ|a lot|\blot\b", r"thoda|थोड़|(?<!very )little", r"bahut kam|बहुत कम|very little", r"nothing|kuch nahi|कुछ नहीं"],
    ("partner", 15): [r"safai|सफ़ाई|सफाई|clean", r"bach|बच्च|child|baby", r"cook|khana|खाना|कुकिंग", r"client|क्लाइंट|baat kar|बात कर", r"behaviou?r|vyavhar|व्यवहार", r"safety|सेफ्टी|सुरक्षा", r"company|कंपनी"],
    ("partner", 17): [r"always|hamesha|हमेशा", r"sometimes|kabhi[- ]kabhi|कभी[- ]?कभी", r"rarely|bahut kam|बहुत कम", r"(?!)"],
    ("partner", 18): [r"bilkul sahi|बिल्कुल सही|बिलकुल सही|fully|perfect", r"mostly|ज़्यादातर|ज्यादातर", r"alag|अलग|different", r"match nahi|match नहीं|not at all"],
    ("partner", 21): [r"jaldi|जल्दी|quick", r"some support|" + LITTLE, r"bahut kam|बहुत कम|very little", r"bilkul nahi|बिल्कुल नहीं|बिलकुल नहीं|not at all"],
    ("partner", 22): [r"\bsab\b|सब|fully|clear", r"mostly|ज़्यादातर|ज्यादातर", r"confus|" + LITTLE, r"kuch nahi|कुछ नहीं|not at all"],
    ("partner", 24): [r"bahut|बहुत|a lot|\blot\b", r"theek|thik|ठीक|fairly", r"kabhi|कभी|sometimes|problem", None],
    ("partner", 27): [r"bahut|बहुत|very high", r"a little|" + LITTLE, r"normal|नॉर्मल|नार्मल|नॉरमल", r"manage|easy|मैनेज|sambhal|संभाल"],
    ("partner", 28): [r"bilkul|बिल्कुल|बिलकुल|fully", r"mostly|ज़्यादातर|ज्यादातर", r"issue|" + LITTLE, None],
    ("partner", 29): [r"(bilkul|बिल्कुल|बिलकुल|complete\w*)( (safe|सेफ))?$", r"mostly", None, None],
    ("partner", 30): [r"\bjobs?\b|जॉब", r"salary|सैलरी|paisa|पैसा|पैसे", r"clients?\b|क्लाइंट", r"placement", r"rehne|रहने|accommodation|stay|room|कमरा", r"emergency|इमरजेंसी", r"\bfood|khana|खाना", None],
    ("partner", 32): [r"definitely|zaroor|ज़रूर|जरूर|bilkul|बिल्कुल|बिलकुल", r"maybe|may be|shayad|शायद", r"(?!)"],
}
AT_ONCE = {("client", 17), ("client", 19), ("client", 20), ("client", 29), ("partner", 17), ("partner", 21), ("partner", 22), ("partner", 28), ("partner", 29), ("partner", 32)}          # here "yes" is an option of the form
SECOND = {("client", 10), ("client", 12), ("client", 28), ("partner", 13), ("partner", 14), ("partner", 18), ("partner", 24)}          # here "yes" says too little: asked once more, with the choices, and then taken
PLAIN_NO = {("client", 10): 4, ("client", 12): 4, ("client", 17): 4, ("client", 19): 4, ("client", 20): 2, ("client", 28): 4, ("client", 29): 2, ("partner", 13): 4, ("partner", 14): 4, ("partner", 17): 4, ("partner", 18): 4, ("partner", 21): 4, ("partner", 22): 4, ("partner", 32): 3}
HEDGE = re.compile(r"\b(but|not|except|although|though|lekin|magar|don'?t|didn'?t|wasn'?t|or|both|no|nahi|nahin)\b|लेकिन|मगर|नहीं|नही|(?<!\S)या(?!\S)|दोनों", re.I)


def ans(v): return dict(status="answered", value=v)


def rating(text, numbers, longest=5):
    """The one rating that was given, in Hindi, English or both: "5", "फाइव स्टार दूँगी", "पाँच में से चार", "full marks". None: no number, two numbers, or something that needs thought"""
    t = re.sub(r"\s+", " ", re.sub(r"(?<=\D)[.]|[.](?=\D|$)|[,!?।;:\"“”…-]", " ", text)).strip().lower()
    if re.search(r"\d[.]\d", t): return None          # 4.5 is not on the form
    t = re.sub(r"\s+", " ", SCALE.sub(" ", t)).strip(); w = W.findall(t); core = [x for x in w if x not in FILL] or w; two = "दो" in w or "do" in w
    if not w: return None
    n = {numbers[x] for x in w if x in numbers and x not in ("do", "दो")}
    if two and not n and (len(core) == 1 or re.search(r"(?<!दे )(?<!de )(?<!\S)(दो|do) (" + STAR + r"|दूँगी|दूंगी|दूँगा|दूंगा|dungi|doongi|dunga|doonga|हैं|है)(?!\S)", t)): n = {2}
    if UNITS.search(t): return None
    if not n and FULL.search(t) and len(w) <= 8: return 5
    if len(n) != 1: return None
    if n == {1} and not (re.search(STAR, t) or GIVE.search(t)) and not all(x in FILL or x in VAGUE or x in YES or x in numbers for x in w): return None          # "ek baat bataiye", "one thing"
    return n.pop() if len(w) <= longest or len(w) <= 14 and (re.search(STAR, t) or GIVE.search(t)) and "?" not in text else None


def plain(form, step, q, text, tries, numbers):
    """The reading of a short answer, or None: ask the model"""
    t = re.sub(r"\s+", " ", re.sub(r"[.,!?।;:\"“”…]", " ", text)).strip().lower(); w = W.findall(t); core = [x for x in w if x not in FILL] or w
    if not w: return None
    if len(w) <= 12 and (AGAIN.match(t) and not (step == "hello" and set(w) & YES) or set(w) <= {"hello", "हेलो", "हैलो", "हलो"}): return dict(status="repeat")
    if len(w) <= 10 and LEAVE.search(t) and not re.search(r"\d|\b(she|he|they|worker|maid|cook)\b", t): return dict(status="stop")
    if len(w) <= 7 and re.match(r"(please |can we |let'?s )?(skip|next|pass)\b|(i )?(don'?t|do not) know\b|no idea|(mujhe )?pata nahi|(मुझे )?(पता नहीं|नहीं पता|याद नहीं)|(ये |यह |इसे |इसको )?(वाला )?(छोड़|छोड)", t) and q: return dict(status="skip")
    if q and len(w) <= 7 and re.search(REFUSE, t): return dict(status="skip")
    if step == "hello" and set(core) <= YES | set("नमस्ते नमस्कार namaste namaskar hello hi speaking बोलिए boliye you are i am this बोल रही रहा बोल bol rahi raha main मैं yes".split()) and set(w) & (YES | {"speaking", "नमस्ते", "नमस्कार", "namaste"}): return ans(True)
    if not q: return None
    k = (form, q["n"]); short = len(w) <= 6
    if q["kind"] == "rating":
        n = {x for x in (rating(text, numbers),) if x}
        if n: return {**ans(n.pop()), "sounds": True}
        n = {numbers[x] for x in w if x in numbers and x not in ("do", "दो")}
        if not n and len(core) == 1 and core[0] in SOUNDS: return {**ans(SOUNDS[core[0]]), "sounds": True}
        if not n and len(w) == 1 and w[0] in SOUNDS: return {**ans(SOUNDS[w[0]]), "sounds": True}
        if not n and len(w) == 2 and w[0] in SOUNDS and w[1] in ("overall", "please", "स्टार", "star", "stars"): return {**ans(SOUNDS[w[0]]), "sounds": True}
        if not n and short and "दो" not in w and all(x in VAGUE | YES | FILL for x in w): return dict(status="unclear")
        return None
    if q["kind"] == "choice":
        hits = [i for i, p in enumerate(CHOICE.get(k, []), 1) if p and re.search(p, t)]
        if short and len(hits) == 1:
            left = re.sub(CHOICE[k][hits[0] - 1], " ", t)          # "not at all" is an option, "not good" is not
            if not HEDGE.search(left): return ans(hits[0])
        if hits: return None
        if set(core) <= YES:
            if k in AT_ONCE or k in SECOND and tries: return ans(1)
            return dict(status="unclear")
        if set(core) <= NO and k in PLAIN_NO: return ans(PLAIN_NO[k])
    return None
