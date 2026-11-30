"""Sample price list for a neighbourhood general store.

Each item lists the names people actually say for it: English, Hindi and
Telugu, in native script and in Latin letters, plus the way speech
recognisers spell English words in each script (for example "షుగర్" for
sugar). Prices are illustrative.
"""

SEED_ITEMS = [
    {"name": "Sugar", "unit": "kg", "price": 46, "max_qty": 20, "te_name": "చక్కెర", "hi_name": "चीनी",
     "aliases": ["sugar", "cheeni", "chini", "shakkar", "चीनी", "शक्कर", "शुगर", "chakkera", "chakkara",
                 "panchadara", "చక్కెర", "పంచదార", "షుగర్"]},
    {"name": "Rice", "unit": "kg", "price": 62, "max_qty": 50, "te_name": "బియ్యం", "hi_name": "चावल",
     "aliases": ["rice", "chawal", "chaawal", "chaval", "चावल", "राइस", "biyyam", "బియ్యం", "రైస్"]},
    {"name": "Atta", "unit": "kg", "price": 48, "max_qty": 30, "te_name": "గోధుమ పిండి", "hi_name": "आटा",
     "aliases": ["atta", "aata", "wheat flour", "flour", "आटा", "गेहूं का आटा", "godhuma pindi", "గోధుమ పిండి",
                 "గోధుమపిండి", "ఆటా"]},
    {"name": "Toor dal", "unit": "kg", "price": 165, "max_qty": 10, "te_name": "కంది పప్పు", "hi_name": "अरहर दाल",
     "aliases": ["toor dal", "tur dal", "toor daal", "arhar dal", "arhar", "तूर दाल", "तुअर दाल", "अरहर दाल",
                 "अरहर", "kandi pappu", "kandipappu", "కంది పప్పు", "కందిపప్పు", "తూర్ దాల్"]},
    {"name": "Moong dal", "unit": "kg", "price": 130, "max_qty": 10, "te_name": "పెసర పప్పు", "hi_name": "मूंग दाल",
     "aliases": ["moong dal", "mung dal", "moong daal", "moong", "मूंग दाल", "मूंग", "pesara pappu",
                 "pesarapappu", "పెసర పప్పు", "పెసరపప్పు", "మూంగ్ దాల్"]},
    {"name": "Sunflower oil", "unit": "litre", "price": 155, "max_qty": 15, "te_name": "నూనె", "hi_name": "तेल",
     "aliases": ["oil", "sunflower oil", "sunflower", "cooking oil", "refined oil", "tel", "तेल", "सूरजमुखी तेल",
                 "ऑयल", "nune", "noone", "నూనె", "ఆయిల్", "సన్ఫ్లవర్ ఆయిల్"]},
    {"name": "Groundnut oil", "unit": "litre", "price": 195, "max_qty": 15, "te_name": "పల్లి నూనె",
     "hi_name": "मूंगफली तेल",
     "aliases": ["groundnut oil", "groundnut", "peanut oil", "mungfali tel", "moongphali tel", "मूंगफली तेल",
                 "मूंगफली का तेल", "palli nune", "pallinune", "పల్లి నూనె", "వేరుశెనగ నూనె"]},
    {"name": "Salt", "unit": "kg", "price": 28, "max_qty": 5, "te_name": "ఉప్పు", "hi_name": "नमक",
     "aliases": ["salt", "namak", "नमक", "सॉल्ट", "uppu", "ఉప్పు", "సాల్ట్"]},
    {"name": "Tea powder", "unit": "packet", "price": 140, "max_qty": 10, "te_name": "టీ పొడి", "hi_name": "चाय पत्ती",
     "aliases": ["tea", "tea powder", "tea leaves", "chai patti", "chaipatti", "chai", "चाय पत्ती", "चायपत्ती",
                 "चाय", "टी", "tea podi", "టీ పొడి", "టీ పౌడర్", "టీ"]},
    {"name": "Milk", "unit": "litre", "price": 56, "max_qty": 10, "te_name": "పాలు", "hi_name": "दूध",
     "aliases": ["milk", "doodh", "dudh", "दूध", "मिल्क", "paalu", "palu", "పాలు", "మిల్క్"]},
    {"name": "Tomato", "unit": "kg", "price": 40, "max_qty": 10, "te_name": "టమాటా", "hi_name": "टमाटर",
     "aliases": ["tomato", "tomatoes", "tamatar", "tamaatar", "टमाटर", "टोमैटो", "tamata", "tamaata", "టమాటా",
                 "టమాట", "టమోటా", "టొమాటో", "టమాటాలు"]},
    {"name": "Green peas", "unit": "kg", "price": 80, "max_qty": 5, "te_name": "బఠాణీ", "hi_name": "मटर",
     "aliases": ["peas", "green peas", "matar", "mattar", "मटर", "हरी मटर", "batani", "bataani", "బఠాణీ",
                 "బఠాణి", "బటాణీ", "పచ్చి బఠాణీ"]},
    {"name": "Onion", "unit": "kg", "price": 38, "max_qty": 15, "te_name": "ఉల్లిపాయ", "hi_name": "प्याज",
     "aliases": ["onion", "onions", "pyaaz", "pyaz", "pyaj", "pyaaj", "प्याज", "अनियन", "ullipaya", "ullipayalu",
                 "ulligadda", "ఉల్లిపాయ", "ఉల్లిపాయలు", "ఉల్లిగడ్డ", "ఉల్లిగడ్డలు", "ఉల్లి", "ఆనియన్"]},
    {"name": "Potato", "unit": "kg", "price": 32, "max_qty": 15, "te_name": "బంగాళాదుంప", "hi_name": "आलू",
     "aliases": ["potato", "potatoes", "aloo", "alu", "aalu", "आलू", "पोटैटो", "bangaladumpa", "aloo gadda",
                 "alugadda", "బంగాళాదుంప", "బంగాళదుంప", "బంగాళాదుంపలు", "ఆలుగడ్డ", "ఆలుగడ్డలు", "ఆలూ",
                 "పొటాటో"]},
    {"name": "Surf Excel 1 kg", "unit": "packet", "price": 145, "max_qty": 10, "te_name": "సర్ఫ్ ఎక్సెల్",
     "hi_name": "सर्फ एक्सेल",
     "aliases": ["surf excel", "surf", "detergent", "washing powder", "सर्फ एक्सेल", "सर्फ", "సర్ఫ్ ఎక్సెల్",
                 "సర్ఫ్", "వాషింగ్ పౌడర్"]},
    {"name": "Bath soap", "unit": "piece", "price": 42, "max_qty": 12, "te_name": "సబ్బు", "hi_name": "साबुन",
     "aliases": ["soap", "bath soap", "sabun", "saabun", "साबुन", "सोप", "sabbu", "సబ్బు", "సబ్బులు", "సోప్"]},
    {"name": "Eggs", "unit": "piece", "price": 7, "max_qty": 60, "te_name": "గుడ్లు", "hi_name": "अंडे",
     "aliases": ["egg", "eggs", "anda", "ande", "अंडा", "अंडे", "एग", "एग्स", "guddu", "gudlu", "kodi guddu",
                 "గుడ్డు", "గుడ్లు", "కోడిగుడ్లు", "కోడి గుడ్లు", "ఎగ్స్"]},
    {"name": "Bread", "unit": "packet", "price": 45, "max_qty": 10, "te_name": "బ్రెడ్", "hi_name": "ब्रेड",
     "aliases": ["bread", "double roti", "ब्रेड", "डबल रोटी", "బ్రెడ్"]},
    {"name": "Maggi noodles", "unit": "packet", "price": 15, "max_qty": 24, "te_name": "మ్యాగీ", "hi_name": "मैगी",
     "aliases": ["maggi", "maggie", "magi", "noodles", "मैगी", "మ్యాగీ", "మ్యాగి", "మాగీ", "నూడుల్స్"]},
    {"name": "Parle-G biscuits", "unit": "packet", "price": 10, "max_qty": 30, "te_name": "బిస్కెట్",
     "hi_name": "बिस्कुट",
     "aliases": ["biscuit", "biscuits", "parle g", "parle", "बिस्कुट", "बिस्किट", "पारले जी", "బిస్కెట్",
                 "బిస్కెట్లు", "బిస్కట్", "పార్లే జి"]},
    {"name": "Turmeric powder", "unit": "packet", "price": 32, "max_qty": 5, "te_name": "పసుపు", "hi_name": "हल्दी",
     "aliases": ["turmeric", "turmeric powder", "haldi", "हल्दी", "pasupu", "పసుపు", "టర్మరిక్"]},
    {"name": "Chilli powder", "unit": "packet", "price": 48, "max_qty": 5, "te_name": "కారం", "hi_name": "लाल मिर्च",
     "aliases": ["chilli powder", "chili powder", "red chilli", "chilli", "mirchi powder", "lal mirch", "mirch",
                 "लाल मिर्च", "मिर्च", "मिर्ची", "karam", "kaaram", "karam podi", "కారం", "కారం పొడి", "మిరప పొడి",
                 "చిల్లీ పౌడర్"]},
    {"name": "Coriander", "unit": "bunch", "price": 10, "max_qty": 10, "te_name": "కొత్తిమీర", "hi_name": "धनिया",
     "aliases": ["coriander", "coriander leaves", "dhaniya", "dhania", "धनिया", "kothimeera", "kottimeera",
                 "kothimira", "కొత్తిమీర"]},
]

# Words that could mean more than one item. The first item is the default,
# and the line is shown in orange so the shopkeeper can pick the right one.
GENERIC_ALIASES = {
    alias: ["Toor dal", "Moong dal"]
    for alias in ("dal", "daal", "dhal", "दाल", "pappu", "పప్పు", "దాల్")
}

# Item names that sound alike in Hindi. Hearing either one asks for a check.
SOUNDALIKE = {
    "matar": "Tomato", "mattar": "Tomato", "मटर": "Tomato",
    "tamatar": "Green peas", "tamaatar": "Green peas", "टमाटर": "Green peas",
}
