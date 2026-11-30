"""Turn what a shopkeeper says into bill actions.

The parser is rule-based, so it runs with no API keys. It understands
Telugu, Hindi and English, in native script or Latin letters, including
mixed sentences such as "రెండు kilo sugar" or "cheeni do kilo".

parse() returns a list of actions, for example
    {"type": "add", "item_id": 1, "name": "Sugar", "qty": 2.0, "status": "ok", ...}
    {"type": "set_final", "amount": 350.0}
    {"type": "done"}
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .catalog import GENERIC_ALIASES, SOUNDALIKE

GREEN = 0.85        # at or above: added as confirmed (green)
MIN_CONF = 0.60     # below: not added at all
EXACT, CHECK, UNUSUAL = 0.95, 0.75, 0.70
FUZZY_HIGH, FUZZY_LOW, FUZZY_MIN = 0.88, 0.72, 0.78

# ------------------------------------------------------------------ text --

_DIGITS = {ord(c): str(i) for i, c in enumerate("०१२३४५६७८९")}
_DIGITS.update({ord(c): str(i) for i, c in enumerate("౦౧౨౩౪౫౬౭౮౯")})
_TOKEN = re.compile(r"₹|\d+(?:[.,/]\d+)?|[^\s\d₹,.!?;:()\[\]{}\"'“”‘’\-–—/|+*&=]+")


def normalize(text: str) -> str:
    """Lower-case and smooth out spelling variants that recognisers produce."""
    text = unicodedata.normalize("NFC", text or "").translate(_DIGITS)
    for ch in ("\u200c", "\u200d", "\u093c"):  # ZWNJ, ZWJ, Devanagari nukta
        text = text.replace(ch, "")
    return text.replace("\u0901", "\u0902").lower()  # chandrabindu -> anusvara


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(normalize(text))


def key(text: str) -> str:
    return " ".join(tokenize(text))


def _words(*phrases: str) -> set[str]:
    return {key(p) for p in phrases}


def _numbers(table: dict[str, float]) -> dict[str, float]:
    return {key(w): value for words, value in table.items() for w in words.split()}


# --------------------------------------------------------------- numbers --

NUMBER_WORDS = _numbers({
    "zero": 0,
    "one ek एक okati ఒకటి oka ఒక": 1,
    "two do दो rendu రెండు": 2,
    "three teen तीन moodu mudu మూడు": 3,
    "four char chaar चार naalugu nalugu నాలుగు": 4,
    "five paanch panch पांच aidu ayidu ఐదు అయిదు": 5,
    "six chhe chhah chah छह छः छे aaru ఆరు": 6,
    "seven saat सात edu ఏడు": 7,
    "eight aath आठ enimidi ఎనిమిది": 8,
    "nine nau नौ tommidi తొమ్మిది": 9,
    "ten das dus दस padi పది": 10,
    "eleven gyarah gyara ग्यारह padakondu పదకొండు": 11,
    "twelve barah bara बारह pannendu పన్నెండు": 12,
    "thirteen terah तेरह padamoodu పదమూడు": 13,
    "fourteen chaudah चौदह padnalugu పద్నాలుగు": 14,
    "fifteen pandrah pandra पंद्रह पन्द्रह padihenu పదిహేను": 15,
    "sixteen solah सोलह padahaaru పదహారు": 16,
    "seventeen satrah सत्रह padihedu పదిహేడు": 17,
    "eighteen atharah athara अठारह paddenimidi పద్దెనిమిది": 18,
    "nineteen unnis उन्नीस pandommidi పందొమ్మిది": 19,
    "twenty bees बीस iravai ఇరవై": 20,
    "pachchis pachees पच्चीस": 25,
    "thirty tees तीस muppai ముప్పై": 30,
    "forty fourty chalis chaalis चालीस nalabhai నలభై": 40,
    "fifty pachas pachaas पचास yabhai yaabhai యాభై": 50,
    "sixty साठ aravai అరవై": 60,
    "seventy sattar सत्तर debbai డెబ్బై": 70,
    "pachhattar पचहत्तर": 75,
    "eighty assi अस्सी enabhai ఎనభై": 80,
    "ninety nabbe नब्बे tombhai తొంభై": 90,
})
HUNDRED = _words("hundred", "sau", "सौ", "vanda", "వంద", "vandalu", "వందలు", "vandala", "వందల", "nooru",
                 "నూరు")
THOUSAND = _words("thousand", "hazaar", "hazar", "हजार", "हज़ार", "veyyi", "వెయ్యి", "velu", "వేలు", "vela",
                  "వేల")
FRACTIONS = _numbers({
    "half haf aadha adha aadhi adhi आधा आधी ara అర": 0.5,
    "quarter pav paav pao पाव paavu pavu పావు": 0.25,
    "pauna पौना muppavu ముప్పావు": 0.75,
    "dedh डेढ़ okatinnara ఒకటిన్నర": 1.5,
    "dhai dhaai ढाई rendunnara రెండున్నర": 2.5,
    "moodunnara మూడున్నర": 3.5,
    "naalugunnara నాలుగున్నర": 4.5,
    "aidunnara ఐదున్నర": 5.5,
})
SAWA = _words("sawa", "sava", "सवा")                     # adds a quarter
SAADHE = _words("saadhe", "sadhe", "saade", "साढ़े")     # adds a half
SOUNDALIKE_NUMBERS = _words(
    "thirteen", "thirty", "fourteen", "forty", "fourty", "fifteen", "fifty", "sixteen", "sixty",
    "seventeen", "seventy", "eighteen", "eighty", "nineteen", "ninety",
    "pandrah", "pandra", "पंद्रह", "पन्द्रह", "pachas", "pachaas", "पचास")
ARTICLES, AND, HALF = _words("a", "an"), _words("and"), _words("half")
GIVE, TWO = _words("de", "दे"), _words("do", "दो")       # "de do" means "give", not "two"

# ----------------------------------------------------------------- units --

_UNIT_WORDS = {
    "kg": "kg kgs kilo kilos kilogram kilograms kilogramme किलो केजी కిలో కిలోలు కిలోల కేజీ kilolu",
    "g": "g gm gms gram grams gramme ग्राम గ్రాము గ్రాములు గ్రాం గ్రాముల",
    "litre": "l lt ltr ltrs litre liter litres liters लीटर लिटर లీటర్ లీటరు లీటర్లు లీటర్ల",
    "ml": "ml millilitre milliliter मिलीलीटर",
    "packet": "packet packets pack packs pkt pkts पैकेट पाकेट ప్యాకెట్ ప్యాకెట్లు ప్యాకెట్స్",
    "piece": "piece pieces pc pcs nag नग पीस ముక్క ముక్కలు పీస్ పీసులు",
    "dozen": "dozen dozens darjan दर्जन డజను డజన్ డజన్లు",
    "bottle": "bottle bottles बोतल బాటిల్ బాటిల్స్",
    "box": "box boxes dabba dibba डब्बा डिब्बा డబ్బా",
    "bunch": "bunch bunches gaddi गड्डी kattu కట్ట కట్టలు",
}
UNITS = {normalize(w): unit for unit, words in _UNIT_WORDS.items() for w in words.split()}
UNIT_KEYS = set(_UNIT_WORDS)
_UNIT_INFO = {"kg": ("mass", 1.0), "g": ("mass", 0.001), "litre": ("volume", 1.0), "ml": ("volume", 0.001),
              "dozen": ("count", 12.0)}


def unit_info(unit: str | None) -> tuple[str, float]:
    return _UNIT_INFO.get(unit or "", ("count", 1.0))


CURRENCY = _words("₹", "rs", "rupees", "rupee", "rupaye", "rupaiye", "rupay", "rupiya", "रुपये", "रुपए",
                  "रुपया", "रूपये", "रूपए", "रुपय", "రూపాయలు", "రూపాయి", "రూపాయల", "rupayalu", "rupailu")

# -------------------------------------------------------------- commands --

COMMANDS = {
    "cancel": ["cancel", "cancel bill", "bill cancel", "cancel the bill", "cancel it", "raddu", "रद्द", "कैंसल",
               "कैंसिल", "రద్దు", "క్యాన్సిల్", "కాన్సిల్", "sab hatao", "sab hata do", "सब हटाओ", "सब हटा दो",
               "anni teeseyi", "అన్నీ తీసేయి"],
    "reopen": ["add to the same list", "add to the same bill", "same list", "same bill", "reopen", "reopen bill",
               "open the bill again", "usi bill mein", "isi bill mein", "usi list mein", "isi list mein", "उसी बिल में",
               "इसी बिल में", "उसी लिस्ट में", "ade bill lo", "adhe bill lo", "అదే బిల్లులో", "అదే బిల్లు", "అదే లిస్ట్"],
    "new_bill": ["new bill", "next bill", "next customer", "naya bill", "agla bill", "नया बिल", "न्यू बिल",
                 "अगला बिल", "kotta bill", "kotha bill", "కొత్త బిల్లు", "కొత్త బిల్", "న్యూ బిల్", "నెక్స్ట్ బిల్"],
    "remove": ["remove", "delete", "take out", "hatao", "hata do", "hatado", "hata", "hataiye", "nikalo",
               "nikal do", "nikaal do", "mat do", "nahi chahiye", "nahin chahiye", "no need", "हटाओ", "हटा दो",
               "हटादो", "हटा", "हटाइए", "निकालो", "निकाल दो", "मत दो", "नहीं चाहिए", "रिमूव", "डिलीट", "vaddu",
               "vadhu", "teeseyi", "teesey", "teeseyandi", "teesei", "teesai", "వద్దు", "తీసేయి", "తీసేయండి",
               "తీసెయ్", "తీసేయ్", "తీసివేయి", "తీసేసి", "రిమూవ్", "డిలీట్"],
    "last": ["last", "last one", "the last one", "last item", "pichla", "pichhla", "pichla wala", "aakhri",
             "akhri", "aakhiri", "पिछला", "पिछला वाला", "आखिरी", "लास्ट", "chivari", "chivaridi", "చివరి",
             "చివరిది", "లాస్ట్"],
    "change": ["change", "change it", "make", "make it", "badlo", "badal do", "badal", "बदलो", "बदल दो", "चेंज",
               "karo", "kar do", "kardo", "kijiye", "करो", "कर दो", "कीजिए", "maarchu", "marchu", "మార్చు",
               "మార్చండి", "ఛేంజ్", "చేంజ్", "cheyyi", "cheyyandi", "chey", "చేయి", "చేయండి", "చెయ్యి",
               "చెయ్యండి", "చెయ్"],
    "final": ["final", "final price", "fix", "fixed", "pakka", "फाइनल", "फायनल", "पक्का", "ఫైనల్"],
    "discount": ["discount", "off", "chhoot", "chhut", "छूट", "डिस्काउंट", "డిస్కౌంట్"],
    "cash": ["cash", "in cash", "by cash", "cash payment", "nakad", "naqad", "nagad", "nagadu", "नकद", "नगद",
             "कैश", "క్యాష్", "కాష్", "నగదు"],
    "upi": ["upi", "u p i", "gpay", "g pay", "google pay", "phonepe", "phone pe", "paytm", "online", "qr",
            "scan", "scanner", "यूपीआई", "यूपीआय", "ऑनलाइन", "गूगल पे", "फोन पे", "पेटीएम", "యూపీఐ", "యుపిఐ",
            "ఆన్లైన్", "గూగుల్ పే", "ఫోన్ పే", "పేటీఎం"],
    "card": ["card", "debit card", "credit card", "swipe", "कार्ड", "కార్డ్", "కార్డు", "డెబిట్ కార్డ్"],
    "khata": ["khata", "khaata", "khate", "khaate", "khate mein", "add to khata", "udhaar", "udhar", "udhari",
              "credit", "on credit", "baaki", "baki", "later", "baad mein", "खाता", "खाते", "खाते में", "उधार",
              "बाकी", "बाद में", "ఖాతా", "ఖాతాలో", "అప్పు", "appu", "బాకీ", "తర్వాత"],
    "done": ["done", "that s all", "thats all", "that is all", "finish", "finished", "complete", "completed",
             "final bill", "bill karo", "bill kar do", "bill banao", "bill bana do", "bas", "bus", "bas itna",
             "itna hi", "itna", "ho gaya", "hogaya", "ho gya", "khatam", "बस", "बस इतना", "हो गया", "होगया",
             "इतना ही", "इतना", "खत्म", "खतम", "डन", "बिल बनाओ", "बिल करो", "anthe", "ante", "antey",
             "ayipoyindi", "aipoyindi", "chaalu", "అంతే", "అయిపోయింది", "ఐపోయింది", "చాలు", "డన్",
             "బిల్ చేయండి", "బిల్లు చేయండి", "బిల్ వేయండి"],
    "how_much": ["how much", "how much is it", "what s the total", "kitna", "kitne", "kitna hua", "kitna huwa",
                 "kitne hue", "kitna hai", "कितना", "कितने", "कितना हुआ", "total", "टोटल", "kul", "कुल",
                 "entha", "enta", "enthaindi", "ఎంత", "ఎంతైంది", "ఎంత అయింది", "mottam", "మొత్తం", "టోటల్"],
    "summary": ["summary", "report", "today s report", "today report", "today s summary", "day summary",
                "aaj ka hisaab", "aaj ka hisab", "hisaab", "hisab", "आज का हिसाब", "हिसाब", "रिपोर्ट",
                "ఈరోజు లెక్క", "లెక్క", "lekka", "రిపోర్ట్"],
    "yes": ["yes", "yeah", "yep", "yup", "ok", "okay", "okey", "okk", "correct", "right", "haan", "haa", "han",
            "ha", "haanji", "haan ji", "ji", "ji haan", "sahi", "sahi hai", "theek", "thik", "theek hai",
            "thik hai", "हां", "हाँ", "हा", "जी", "जी हां", "ठीक", "ठीक है", "सही", "सही है", "ओके", "sare",
            "sari", "సరే", "సరి", "avunu", "అవును", "ఓకే", "కరెక్ట్"],
    "no": ["no", "nope", "nahi", "nahin", "nai", "na", "naa", "नहीं", "नही", "ना", "kaadu", "kadu", "కాదు"],
}
PAYMENTS = ("cash", "upi", "card", "khata")
_PHRASES = sorted(
    ((tuple(tokenize(p)), cat) for cat, phrases in COMMANDS.items() for p in phrases if tokenize(p)),
    key=lambda x: -len(x[0]))

STOPWORDS = _words(
    "and", "aur", "और", "then", "phir", "fir", "फिर", "also", "bhi", "भी", "plus", "with", "mariyu", "మరియు",
    "inka", "ఇంకా", "kuda", "kooda", "కూడా", "please", "pls", "plz", "bhai", "bhaiya", "bhaiyya", "anna",
    "అన్నా", "అన్న", "akka", "అక్క", "garu", "గారు", "sir", "madam", "ji", "the", "of", "for", "to", "is", "it",
    "its", "this", "that", "these", "give", "me", "i", "we", "want", "need", "add", "put", "get", "some", "ka",
    "ki", "ke", "का", "की", "के", "ko", "को", "de", "दे", "dedo", "dijiye", "दीजिए", "दीजिये", "chahiye",
    "चाहिए", "kavali", "kaavali", "కావాలి", "ivvandi", "ఇవ్వండి", "ivvu", "ఇవ్వు", "paid", "pay", "payment",
    "by", "in", "through", "via", "se", "से", "mein", "में", "lo", "లో", "ni", "ని", "ku", "కు", "కి", "s",
    "are", "was", "hai", "है", "hain", "हैं", "ho", "हो", "yeh", "ye", "ये", "यह", "idi", "ఇది", "adi", "అది",
    "per", "worth", "only", "just", "sirf", "सिर्फ", "matrame", "మాత్రమే", "more", "kuch", "कुछ", "meri",
    "mera", "mere", "मेरा", "मेरी", "naaku", "నాకు", "maaku", "మాకు", "item", "items", "list", "wala", "wali",
    "वाला", "वाली", "chesi", "చేసి", "ga", "గా", "andi", "అండి", "um", "uh", "hmm")


# ----------------------------------------------------------------- spans --

@dataclass
class Span:
    kind: str                  # "item", "unknown" or "qty"
    start: int
    end: int
    item: dict | None = None
    conf: float = EXACT
    alts: list = field(default_factory=list)
    note: str = ""
    value: float = 0.0
    unit: str | None = None
    currency: bool = False
    soundalike_number: bool = False
    words: list = field(default_factory=list)


@dataclass
class Index:
    exact: dict
    generic: dict
    soundalike: dict
    longest: int


def build_index(items: list[dict]) -> Index:
    exact, longest = {}, 1
    for it in items:
        for alias in (it["name"], *it.get("aliases", [])):
            k = key(alias)
            if k and k not in exact:
                exact[k] = it
                longest = max(longest, k.count(" ") + 1)
    by_name = {it["name"].lower(): it for it in items}
    generic = {}
    for alias, names in GENERIC_ALIASES.items():
        found = [by_name[n.lower()] for n in names if n.lower() in by_name]
        if found:
            generic[key(alias)] = found
    soundalike = {key(a): by_name[n.lower()] for a, n in SOUNDALIKE.items() if n.lower() in by_name}
    return Index(exact, generic, soundalike, longest)


def _find_commands(toks: list[str]) -> tuple[list[tuple[int, int, str]], set[int]]:
    hits, used = [], set()
    for ptoks, cat in _PHRASES:
        n = len(ptoks)
        for i in range(len(toks) - n + 1):
            if tuple(toks[i:i + n]) == ptoks and not used.intersection(range(i, i + n)):
                hits.append((i, i + n, cat))
                used.update(range(i, i + n))
    return sorted(hits), used


def _find_items(toks: list[str], idx: Index, blocked: set[int]) -> tuple[list[Span], set[int]]:
    spans, used, i = [], set(), 0
    while i < len(toks):
        hit = None
        for n in range(min(idx.longest, len(toks) - i), 0, -1):
            if blocked.intersection(range(i, i + n)):
                continue
            k = " ".join(toks[i:i + n])
            if k in idx.exact:
                it = idx.exact[k]
                hit = Span("item", i, i + n, item=it, words=toks[i:i + n])
                other = idx.soundalike.get(k)
                if other and other["id"] != it["id"]:
                    hit.conf, hit.alts = CHECK, [other]
                    hit.note = f"{it['name']} or {other['name']}?"
                break
            if k in idx.generic:
                first, *rest = idx.generic[k]
                hit = Span("item", i, i + n, item=first, conf=CHECK, alts=rest, words=toks[i:i + n],
                           note=" or ".join(x["name"] for x in idx.generic[k]) + "?")
                break
        if hit:
            spans.append(hit)
            used.update(range(hit.start, hit.end))
            i = hit.end
        else:
            i += 1
    return spans, used


def _digits(t: str) -> float | None:
    if not t[:1].isdigit():
        return None
    try:
        if "/" in t:
            a, b = t.split("/", 1)
            return float(a) / float(b) if float(b) else None
        if "," in t:
            a, b = t.split(",", 1)
            return float(a + b) if len(b) == 3 else float(f"{a}.{b}")
        return float(t)
    except ValueError:
        return None


def _parse_number(toks: list[str], i: int, blocked: set[int]):
    """Read a number starting at i. Returns (value, next_index, soundalike) or None."""
    def ok(k: int) -> bool:
        return k < len(toks) and k not in blocked

    def and_half(j: int, value: float, sound: bool):
        if ok(j + 2) and toks[j] in AND and toks[j + 1] in ARTICLES and toks[j + 2] in HALF:
            return value + 0.5, j + 3, sound          # "two and a half"
        if ok(j + 1) and toks[j] in AND and toks[j + 1] in HALF:
            return value + 0.5, j + 2, sound
        return value, j, sound

    if not ok(i):
        return None
    t = toks[i]
    v = _digits(t)
    if v is not None:
        return and_half(i + 1, v, False)
    if t in TWO and i > 0 and toks[i - 1] in GIVE:
        return None
    if t in FRACTIONS:
        j = i + 1
        if ok(j + 1) and toks[j] in ARTICLES and toks[j + 1] in UNITS:
            j += 1                                    # "half a kilo"
        return FRACTIONS[t], j, False
    if t in SAWA or t in SAADHE:
        extra = 0.25 if t in SAWA else 0.5
        nxt = _parse_number(toks, i + 1, blocked)
        if nxt and nxt[0] >= 1:
            return nxt[0] + extra, nxt[1], nxt[2]
        if t in SAWA and ok(i + 1) and toks[i + 1] in UNITS:
            return 1.25, i + 1, False                 # "sawa kilo"
        return None

    total, current, j, used, sound = 0.0, 0.0, i, False, False
    while ok(j):
        w = toks[j]
        if w in NUMBER_WORDS:
            if w in TWO and j > 0 and toks[j - 1] in GIVE:
                break
            val = NUMBER_WORDS[w]
            if current == 0:
                current = val
            elif (current >= 20 and current % 10 == 0 and val < 10) or \
                    (current >= 100 and current % 100 == 0 and val < 100):
                current += val                        # "twenty two", "iravai rendu", "do sau pachas"
            else:
                break
            sound = sound or w in SOUNDALIKE_NUMBERS
        elif w in HUNDRED:
            current = (current or 1) * 100
        elif w in THOUSAND:
            total, current = total + (current or 1) * 1000, 0.0
        else:
            break
        used, j = True, j + 1
    if not used:
        return None
    return and_half(j, total + current, sound)


def _parse_quantity(toks: list[str], i: int, blocked: set[int]) -> Span | None:
    def ok(k: int) -> bool:
        return k < len(toks) and k not in blocked

    start, currency = i, False
    if ok(i) and toks[i] in CURRENCY and ok(i + 1):
        currency, i = True, i + 1                     # "₹ 350", "rs 40"
    num = _parse_number(toks, i, blocked)
    if num is None:
        if not currency and ok(i + 1) and toks[i] in ARTICLES and toks[i + 1] in UNITS:
            num = (1.0, i + 1, False)                 # "a kilo", "a dozen"
        else:
            return None
    value, j, sound = num
    unit = None
    if ok(j) and toks[j] in CURRENCY:
        currency, j = True, j + 1
    elif not currency and ok(j) and toks[j] in UNITS:
        unit, j = UNITS[toks[j]], j + 1
    return Span("qty", start, j, value=value, unit=unit, currency=currency, soundalike_number=sound,
                words=toks[start:j])


def _find_quantities(toks: list[str], blocked: set[int]) -> tuple[list[Span], set[int]]:
    spans, used, i = [], set(), 0
    while i < len(toks):
        q = None if i in blocked else _parse_quantity(toks, i, blocked)
        if q:
            spans.append(q)
            used.update(range(q.start, q.end))
            i = q.end
        else:
            i += 1
    return spans, used


def _leftover_runs(toks: list[str], blocked: set[int]) -> list[list[int]]:
    runs, cur = [], []
    for k, t in enumerate(toks):
        if k in blocked or t in STOPWORDS or t in UNITS or t in CURRENCY:
            if cur:
                runs.append(cur)
            cur = []
        else:
            cur.append(k)
    if cur:
        runs.append(cur)
    return runs


def _fuzzy(toks: list[str], run: list[int], idx: Index) -> Span | None:
    """Closest catalog name for words that didn't match exactly."""
    best_ratio, best = 0.0, None
    for n in range(min(3, len(run)), 0, -1):
        for s in range(len(run) - n + 1):
            phrase = " ".join(toks[k] for k in run[s:s + n])
            if len(phrase) < 3:
                continue
            for alias, it in idx.exact.items():
                if abs(len(alias) - len(phrase)) > 4:
                    continue
                r = SequenceMatcher(None, phrase, alias).ratio()
                if r > best_ratio:
                    best_ratio, best = r, (it, run[s], run[s + n - 1] + 1, phrase)
    if not best or best_ratio < FUZZY_MIN:
        return None
    it, start, end, phrase = best
    conf = FUZZY_HIGH if best_ratio >= 0.9 else FUZZY_LOW
    note = "" if conf >= GREEN else f"Heard “{phrase}”"
    return Span("item", start, end, item=it, conf=conf, note=note, words=toks[start:end])


def _pair(things: list[Span], qtys: list[Span]) -> tuple[list[tuple[Span, Span | None]], list[Span]]:
    """Attach each item to its quantity, whether the quantity comes before
    ("2 kilo sugar") or after ("cheeni do kilo")."""
    things = sorted(things, key=lambda s: s.start)
    qtys = sorted(qtys, key=lambda s: s.start)
    if not things:
        return [], qtys
    qty_first = bool(qtys) and qtys[0].start < things[0].start
    got, taken = {}, set()

    def window(n: int, side: str) -> Span | None:
        t = things[n]
        if side == "before":
            lo = things[n - 1].end if n else -1
            c = [q for q in qtys if q.start >= lo and q.end <= t.start and id(q) not in taken]
            return c[-1] if c else None
        hi = things[n + 1].start if n + 1 < len(things) else 10 ** 9
        c = [q for q in qtys if q.start >= t.end and q.end <= hi and id(q) not in taken]
        return c[0] if c else None

    for side in (("before", "after") if qty_first else ("after", "before")):
        for n in range(len(things)):
            if n not in got:
                q = window(n, side)
                if q:
                    got[n] = q
                    taken.add(id(q))
    return [(t, got.get(n)) for n, t in enumerate(things)], [q for q in qtys if id(q) not in taken]


# --------------------------------------------------------------- actions --

def _fmt(n: float) -> str:
    return f"{n:g}"


def item_payload(it: dict, lang: str) -> dict:
    local = it.get("te_name") if lang.startswith("te") else it.get("hi_name") if lang.startswith("hi") else ""
    return {"item_id": it["id"], "name": it["name"], "local_name": local or "", "unit": it["unit"],
            "price": float(it["price"])}


def _qty_in_item_unit(item: dict, q: Span | None) -> tuple[float, float, list[str]]:
    if q is None:
        return 1.0, CHECK, ["Quantity not heard, 1 assumed"]
    if q.currency:
        return q.value / float(item["price"]), EXACT, [f"₹{_fmt(q.value)} worth"]
    conf, notes = EXACT, []
    if q.unit is None:
        qty = q.value
    else:
        cat, factor = unit_info(q.unit)
        if cat == unit_info(item["unit"])[0]:
            qty = q.value * factor
        else:
            qty, conf = q.value, CHECK
            notes.append("Check the unit")
    if q.soundalike_number:
        conf = min(conf, CHECK)
        notes.append("Check the number")
    return qty, conf, notes


def _add_action(span: Span, q: Span | None, lang: str, heard: str) -> dict | None:
    it = span.item
    qty, conf, notes = _qty_in_item_unit(it, q)
    conf = min(conf, span.conf)
    notes = ([span.note] if span.note else []) + notes
    if qty <= 0:
        return None
    if qty > float(it.get("max_qty") or 50):
        conf = min(conf, UNUSUAL)
        notes.append("Unusual quantity")
    if conf < MIN_CONF:
        return None
    return {"type": "add", **item_payload(it, lang), "qty": qty, "confidence": round(conf, 2),
            "status": "ok" if conf >= GREEN else "check", "note": "; ".join(notes),
            "alternatives": [item_payload(x, lang) for x in span.alts], "heard": heard}


def _unknown_action(span: Span, q: Span) -> dict:
    unit = q.unit or "piece"
    cat, factor = unit_info(unit)
    if cat in ("mass", "volume"):
        base, qty = ("kg" if cat == "mass" else "litre"), q.value * factor
    elif unit == "dozen":
        base, qty = "piece", q.value * 12
    else:
        base, qty = unit, q.value
    return {"type": "unknown_item", "name": " ".join(span.words), "qty": qty, "unit": base}


def _heard(toks: list[str], span: Span, q: Span | None) -> str:
    if q is None:
        return " ".join(toks[span.start:span.end])
    return " ".join(toks[min(span.start, q.start):max(span.end, q.end)])


def parse(text: str, items: list[dict], lang: str = "en-IN") -> list[dict]:
    toks = tokenize(text)
    if not toks:
        return [{"type": "not_understood", "text": text}]
    idx = build_index(items)

    hits, cmd_used = _find_commands(toks)
    cats = [c for _, _, c in hits]
    has = set(cats)
    mentions, item_used = _find_items(toks, idx, cmd_used)
    qtys, qty_used = _find_quantities(toks, cmd_used | item_used)
    unknowns = []
    for run in _leftover_runs(toks, cmd_used | item_used | qty_used):
        fz = _fuzzy(toks, run, idx)
        if fz:
            mentions.append(fz)
        else:
            unknowns.append(Span("unknown", run[0], run[-1] + 1, words=[toks[k] for k in run]))
    mentions.sort(key=lambda s: s.start)

    actions: list[dict] = []
    if "cancel" in has and not mentions:
        return [{"type": "cancel"}]
    if "reopen" in has:
        actions.append({"type": "reopen"})
    if "new_bill" in has:
        actions.append({"type": "new_bill"})
    if "remove" in has or ("cancel" in has and mentions):
        if mentions:
            return actions + [{"type": "remove", **item_payload(m.item, lang)} for m in mentions]
        return actions + [{"type": "remove_last"}]
    if "how_much" in has and mentions and not qtys:
        # A price question ("tamatar kitne ka hai?") answers without touching the bill.
        return actions + [{"type": "price_info", **item_payload(m.item, lang)} for m in mentions]
    if "no" in has and not qtys:
        m = mentions[0] if mentions else None
        return actions + [{"type": "reject", **(item_payload(m.item, lang) if m else {})}]
    if "yes" in has and not qtys:
        m = mentions[0] if mentions else None
        actions.append({"type": "confirm", **(item_payload(m.item, lang) if m else {})})
        mentions = []

    if "change" in has and mentions:
        pairs, qtys = _pair(mentions, qtys)
        for span, q in pairs:
            a = _add_action(span, q, lang, _heard(toks, span, q)) if q else None
            if a:
                a["type"] = "change"
                actions.append(a)
    else:
        # Real items claim quantities first; unknown words only get what's left.
        pairs, qtys = _pair(mentions, qtys)
        for span, q in pairs:
            a = _add_action(span, q, lang, _heard(toks, span, q))
            if a:
                actions.append(a)
        upairs, qtys = _pair(unknowns, qtys)
        for span, q in upairs:
            if q is not None and not q.currency:
                actions.append(_unknown_action(span, q))
            elif q is not None:
                qtys.append(q)            # "₹40" next to an unknown word is still a price

    amount = next((q.value for q in qtys if q.unit is None), None)
    if "final" in has:
        if amount is not None:
            actions.append({"type": "set_final", "amount": amount})
            amount = None
        else:
            has.add("done")
    if "discount" in has and amount is not None:
        actions.append({"type": "discount", "amount": amount})
        amount = None
    pay = [c for c in cats if c in PAYMENTS]
    if pay:
        actions.append({"type": "payment", "method": pay[-1]})
    if "done" in has:
        actions.append({"type": "done"})
    if "how_much" in has:
        actions.append({"type": "how_much"})
    if "summary" in has:
        actions.append({"type": "summary"})
    if not actions:
        if amount is not None:
            return [{"type": "number", "value": amount}]
        return [{"type": "not_understood", "text": text}]
    return actions


def from_ai(guesses: list, items: list[dict], lang: str) -> list[dict]:
    """Turn an AI model's guesses into add actions that still need a check."""
    by_id = {it["id"]: it for it in items}
    actions = []
    for g in guesses if isinstance(guesses, list) else []:
        try:
            it = by_id[int(g["item_id"])]
            value = float(g.get("qty") or 1)
        except (KeyError, TypeError, ValueError):
            continue
        unit = UNITS.get(normalize(str(g.get("unit") or "")))
        span = Span("item", 0, 0, item=it, conf=CHECK, note="AI guess, please check")
        a = _add_action(span, Span("qty", 0, 0, value=value, unit=unit), lang, heard="")
        if a:
            actions.append(a)
    return actions


def suggest(text: str, items: list[dict], lang: str = "en-IN", n: int = 3) -> list[dict]:
    """The closest catalog items to words Bolo couldn't place, best first.

    Used after two failed tries in a row, so the shopkeeper can tap the right
    item instead of repeating it a third time.
    """
    toks = [t for t in tokenize(text) if t not in STOPWORDS and t not in UNITS and t not in CURRENCY
            and t not in NUMBER_WORDS and t not in FRACTIONS and not t[:1].isdigit()]
    phrases = {" ".join(toks[i:i + k]) for k in (1, 2, 3) for i in range(len(toks) - k + 1)}
    phrases = {p for p in phrases if len(p) >= 2}
    if not phrases:
        return []
    best: dict[int, float] = {}
    for it in items:
        for alias in (it["name"], *it.get("aliases", [])):
            a = key(alias)
            if not a:
                continue
            score = max(SequenceMatcher(None, p, a).ratio() for p in phrases)
            if score > best.get(it["id"], 0.0):
                best[it["id"]] = score
    by_id = {it["id"]: it for it in items}
    ranked = sorted(best.items(), key=lambda kv: -kv[1])
    return [{**item_payload(by_id[i], lang), "score": round(sc, 2)} for i, sc in ranked[:n] if sc >= 0.4]
