"""The other two versions: the client call in Hinglish and the partner call in English. Same forms, same voice.
The questions have no names in them, so they are always ready. Reactions that are the same words in another version are shared, and were not recorded twice."""
from bank import BANK, PLAIN
from calls import CALLS, SHEET

R_HI = ("एक से पाँच में कितना देंगे?", "Ek se paanch mein kitna denge?")
R_EN = "What number would you give, from one to five?"
YN_HI = ("हाँ, शायद, या नहीं?", "Haan, shayad, ya nahi?")


def q(n, line, again=None): return (n, line, again or line, [], None)


CLIENT_HI = {**{k: CALLS["partner"][k] for k in ("acks", "sorry", "faq")}, "flags": {}, "ack_for": {},
    "open": [(("नमस्ते, क्या मेरी बात रोहन मेहता जी से हो रही है?", "Namaste, kya meri baat Rohan Mehta ji se ho rahi hai?"), []),
             (("मैं Eyry की तरफ़ से एक AI assistant बोल रही हूँ। आपकी hiring के बारे में feedback लेना था, और यह call record हो रही है। क्या अभी बात हो सकती है?", "Main Eyry ki taraf se ek AI assistant bol rahi hoon. Aapki hiring ke baare mein feedback lena tha, aur yeh call record ho rahi hai. Kya abhi baat ho sakti hai?"), []),
             (("शुक्रिया। मेरे पास लिखा है कि आपने दो नवंबर को गुरुग्राम में सुनीता देवी जी को full-time cook के काम के लिए hire किया, और आपकी तरफ़ से पूजा जी Relationship Manager हैं। क्या यह सब सही है?", "Shukriya. Mere paas likha hai ki aapne do November ko Gurugram mein Sunita Devi ji ko full-time cook ke kaam ke liye hire kiya, aur aapki taraf se Puja ji Relationship Manager hain. Kya yeh sab sahi hai?"), [])],
    "ask": [
        q(10, ("क्या आपको Eyry से सही worker मिला?", "Kya aapko Eyry se sahi worker mila?"), ("पूरी तरह सही, mostly, थोड़ा सही, या satisfied नहीं?", "Poori tarah sahi, mostly, thoda sahi, ya satisfied nahi?")),
        q(11, ("हमने जो candidates भेजे, उनकी quality को एक से पाँच में कितना देंगे?", "Humne jo candidates bheje, unki quality ko ek se paanch mein kitna denge?"), R_HI),
        q(12, ("क्या आपकी requirements पूरी हुईं? पूरी तरह, mostly, थोड़ी, या बिल्कुल नहीं?", "Kya aapki requirements poori hui? Poori tarah, mostly, thodi, ya bilkul nahi?")),
        q(13, ("सही candidates भेजने में हमें कितने दिन लगे?", "Sahi candidates bhejne mein humein kitne din lage?")),
        q(14, ("Hiring के दौरान कोई परेशानी हुई?", "Hiring ke dauraan koi pareshani hui?")),
        q(15, ("अब आपके Relationship Manager की बात। उन्हें एक से पाँच में कितना देंगे?", "Ab aapke Relationship Manager ki baat. Unhe ek se paanch mein kitna denge?"), R_HI),
        q(16, ("उनका support कैसा था? बहुत अच्छा, अच्छा, average, या ख़राब?", "Unka support kaisa tha? Bahut achha, achha, average, ya kharab?")),
        q(17, ("क्या उन्होंने process, pricing और replacement policy साफ़ समझाई? पूरी तरह, mostly, थोड़ी, या नहीं?", "Kya unhone process, pricing aur replacement policy saaf samjhayi? Poori tarah, mostly, thodi, ya nahi?")),
        q(18, ("बातचीत में वो कितने professional थे, एक से पाँच में?", "Baatcheet mein woh kitne professional the, ek se paanch mein?"), R_HI),
        q(19, ("क्या वो follow up करते थे? हाँ, कभी-कभी, बहुत कम, या कभी नहीं?", "Kya woh follow up karte the? Haan, kabhi-kabhi, bahut kam, ya kabhi nahi?")),
        q(20, ("क्या आप उनके साथ फिर काम करना चाहेंगे?", "Kya aap unke saath phir kaam karna chahenge?"), YN_HI),
        q(21, ("अब अपने worker को एक से पाँच में नंबर दीजिए। पहले, punctuality?", "Ab apne worker ko ek se paanch mein number dijiye. Pehle, punctuality?"), R_HI),
        q(22, ("साफ़-सफ़ाई को कितना देंगे?", "Saaf-safai ko kitna denge?"), R_HI),
        q(23, ("और behaviour को?", "Aur behaviour ko?"), R_HI),
        q(24, ("काम की quality को?", "Kaam ki quality ko?"), R_HI),
        q(25, ("Communication को कितना?", "Communication ko kitna?"), R_HI),
        q(26, ("और भरोसे को कितना देंगे?", "Aur bharose ko kitna denge?"), R_HI),
        q(27, ("और overall, worker को कितना देंगे?", "Aur overall, worker ko kitna denge?"), R_HI),
        q(28, ("क्या आप Eyry से फिर hire करेंगे? Definitely, probably, शायद, या नहीं?", "Kya aap Eyry se phir hire karenge? Definitely, probably, shayad, ya nahi?")),
        q(29, ("क्या आप दूसरों को Eyry recommend करेंगे?", "Kya aap doosron ko Eyry recommend karenge?"), YN_HI),
        q(30, ("हमें सबसे पहले क्या सुधारना चाहिए? जैसे candidates की quality, जल्दी hiring, communication, या कुछ और?", "Humein sabse pehle kya sudhaarna chahiye? Jaise candidates ki quality, jaldi hiring, communication, ya kuch aur?"), CALLS["partner"]["ask"][21][2]),
        q(31, ("आप हमसे और कौन सी services चाहेंगे?", "Aap humse aur kaun si services chahenge?")),
        q(32, ("आख़िरी सवाल। कोई feedback या suggestion?", "Aakhri sawaal. Koi feedback ya suggestion?")),
    ]}

PARTNER_EN = {**{k: CALLS["client"][k] for k in ("acks", "sorry")}, "flags": CALLS["partner"]["flags"],
    "faq": {"confidential": "Your answers stay confidential. Your employer will not be told."},
    "ack_for": {(28, "Thoda issue hai"): "That's important. I'm noting it separately for the team."},
    "open": [("Hello, am I speaking with Rekha Kumari?", []),
             ("I'm an AI assistant calling from Eyry, with a few questions about your work. This call is recorded. Can you talk freely right now?", []),
             ("Thank you. I have that you're from Ranchi, Jharkhand, and since the fifth of October you've worked in housekeeping for Kavita Arora. Sapna is your Relationship Manager. Is that all correct?", [])],
    "ask": [
        q(9, "Let's start with the training centre in Gurugram. From one to five, where five is excellent, how was it overall?", R_EN),
        q(10, "How was the place you stayed in there?", R_EN),
        q(11, "And the food there?", R_EN),
        q(12, "How clean was it?", R_EN),
        q(13, "Did you get respect and support there? Very good, okay, a little less, or none?"),
        q(14, "Did you learn something new? A lot, a little, very little, or nothing?"),
        q(15, "Which training helped you most? For example cleaning, child care, cooking, talking to clients, or safety?", "If you had to pick only one, what would it be?"),
        q(16, "How was your trainer's behaviour, from one to five?", R_EN),
        q(17, "Did the trainers explain clearly and help you? Always, sometimes, rarely, or no?"),
        q(18, "Now, about your job. Did it match your skills and choice? Fully, mostly, a little different, or not at all?"),
        q(19, "How happy are you with how quickly you got the job, from one to five?", R_EN),
        q(20, "How was your Relationship Manager's behaviour, from one to five?", R_EN),
        q(21, "Did they solve your problems? Quickly, with some support, very little, or not at all?"),
        q(22, "Were salary, leave and work explained clearly? Fully, mostly, with some confusion, or not at all?"),
        q(23, "Now, about your client. From one to five, how do they behave with you?", R_EN),
        q(24, "Do they respect you? A lot, fairly well, sometimes there's a problem, or no?"),
        q(25, "How is your stay at their home, from one to five?", R_EN),
        q(26, "And the food at their home?", R_EN),
        q(27, "How is the work pressure? Very high, a little high, normal, or easy to manage?"),
        q(28, "Are they giving the work and salary they promised? Fully, mostly, some issue, or no?"),
        q(29, "Do you feel safe in your job? Completely, mostly, sometimes unsafe, or not safe?"),
        q(30, "What should we improve most? For example jobs, salary, clients, the place to stay, or emergency support?", "If you had to pick only one, what would it be?"),
        q(31, "What do you like most about Eyry?"),
        q(32, "Would you like to keep working with Eyry? Definitely, maybe, or no?"),
        q(33, "How would you rate Eyry overall, from one to five?", R_EN),
        q(34, "Last one. Any suggestion or message for the Eyry team?"),
    ]}

ONLY_WORK = {"only_if_crowded", "only_if_it_was_bad_and_is_better_now", "only_if_extra_work", "only_if_they_learnt_something", "only_if_own_room", "only_if_someone_helped_them"}
BANK_HI = {**{k: v for k, v in BANK["partner"].items() if k not in ONLY_WORK},
    "q_who_is_calling": ("मैं Eyry की तरफ़ से बोल रही हूँ, जो घरों के लिए staff ढूँढती है।", "Main Eyry ki taraf se bol rahi hoon, jo gharon ke liye staff dhoondhti hai."),
    "q_who_sees_answers": ("आपके जवाब Eyry team के पास जाते हैं, ताकि service बेहतर हो।", "Aapke jawab Eyry team ke paas jaate hain, taaki service behtar ho.")}
BANK_EN = {**{k: v for k, v in BANK["client"].items() if k not in ("only_if_they_told_family", "only_if_news_about_their_family")}, "q_who_sees_answers": PARTNER_EN["faq"]["confidential"]}
CLIENT_HI["faq"] = {"confidential": BANK_HI["q_who_sees_answers"]}

CALLS.update(client_hi=CLIENT_HI, partner_en=PARTNER_EN)
SHEET.update(client_hi=SHEET["client"], partner_en=SHEET["partner"])
BANK.update(client_hi=BANK_HI, partner_en=BANK_EN)
PLAIN.update(client_hi={"hello": PLAIN["partner"]["hello"], "details": ("शुक्रिया। आपकी hiring की जानकारी मेरे पास है। क्या वह सब सही है?", "Shukriya. Aapki hiring ki jaankari mere paas hai. Kya woh sab sahi hai?")},
             partner_en={"hello": PLAIN["client"]["hello"], "details": "Thank you. I have your work details here from the call sheet. Are they all correct?"})
EXTRA_EN = {"urgent": "I'm so sorry to hear that. If you are in danger right now, please call one one two. I'm marking this as urgent for the team."}
