# Bolo: speak the bill

Voice-first billing for India's small shops. The shopkeeper reads the customer's list out loud, in Telugu, Hindi, English or a mix of them, and Bolo turns it into a priced bill, settles the bargained price, prints the receipt and keeps the day's accounts.

**Theme:** Livelihoods and small business

**The core flow, end to end:** speak the list → items appear on a live bill with prices → check anything Bolo is unsure about → correct by voice → agree the final price → say "done" → printable receipt → tag the payment → today's sales add up.

Today, a general store copies every list by hand, item by item, then adds it up. Bolo removes that step: what the shopkeeper already says aloud becomes the bill.

## Run it

You need Docker. No API keys and no `.env` file are required.

```bash
docker compose up --build
```

Then open **http://localhost:8000** in **Chrome or Edge**, tap the red button and allow the microphone.

Voice needs Chrome or Edge, because Bolo uses the browser's built-in speech recognition. Every other browser can still use the typed box and the example buttons, which go through exactly the same parser.

## Try it

Pick the language you'll speak in, tap the mic and read these lines one at a time. The "Try saying" buttons under the text box do the same thing without a microphone.

| Telugu | Hindi | English | What happens |
|---|---|---|---|
| రెండు కిలోల చక్కెర, ఒక లీటర్ నూనె | दो किलो चीनी, एक लीटर तेल | 2 kilo sugar, 1 litre oil | Two lines added, priced from the price list |
| అర కిలో పప్పు | आधा किलो मटर | half kilo dal | Added in **orange**: dal could be toor or moong; matar sounds like tamatar |
| సరే | हाँ | haan | Confirms the orange item |
| నూనె తీసేయి | तेल हटाओ | remove the oil | Removes that line |
| 250 ఫైనల్ | 150 फाइनल | 250 final | Agreed price after bargaining; the discount is shown |
| అంతే | बस | done | Finishes the bill, saves it and opens the receipt |
| UPI | कैश | paid by UPI | Tags the payment |
| ఎంత | कितना हुआ | how much | Reads the total aloud. Otherwise Bolo stays silent |

More things it understands:

- **Quantities in any of the three languages:** digits, number words (రెండు, do, twenty two), fractions (అర, aadha, pav, dedh, dhai, sawa, saadhe, one and a half), grams, ml, dozens, packets and bunches.
- **Either word order:** "2 kilo sugar" and "cheeni do kilo" both work.
- **Buying by value:** "20 rupees ka dhaniya" adds ₹20 worth of coriander.
- **Changes:** "change sugar to 3 kilo", "चीनी तीन किलो करो", "remove the last one", "cancel bill".
- **New items:** "2 kilo jeera" when jeera isn't on the list makes Bolo ask for its price. Saying "400" adds jeera to the price list and to the bill.
- **Discounts:** "20 rupees discount".
- **Bill timing:** pauses keep the bill open. It finishes on "done", or by itself after 5 minutes with nothing added (if anything is still orange, it stays open and says why). For a demo, open `http://localhost:8000/?autofinish=20` to make it 20 seconds.
- **Reopening:** "add to the same list", "उसी बिल में" or "అదే బిల్లులో" reopens a finished bill. Finishing it again replaces the saved version, so nothing is counted twice.
- **Khata:** "add to khata", "udhaar" or "అప్పు" marks the bill as credit to collect later.

## When things go wrong

| Situation | What Bolo does |
|---|---|
| It's sure about an item | Adds it in green with a short chime |
| It's unsure (sound-alike items like matar and tamatar, a word that could mean two items, a number like fifteen or fifty, an unusual quantity, a missing quantity or unit) | Adds it in **orange** with the reason, and offers the alternatives as buttons. The bill can't be finished until every orange line is confirmed ("haan", or a tap) or removed ("no") |
| It can't make out the words at all | Adds nothing and says "Didn't catch that" |
| Slightly different spellings from the recogniser, like "chakera" | Matches the closest name on the price list |
| A price question, like "how much are tomatoes?" or "టమాటా ఎంత" | Shows the price without touching the bill |
| Background chatter | Changes nothing. If it happens to name an item, that item is added in orange for a check |
| The final price is higher than the bill total | Refused, since that's almost always a misheard number |
| An item that isn't on the price list | Asks for its price before the bill can be finished |
| It misses twice in a row | Shows its top three guesses from the price list as buttons, plus "None of these" |
| Speech fails completely | Type in the box, edit any quantity on the bill, or tap ✓ and ✕ |

## How it works

```
Chrome speech recognition (te-IN / hi-IN / en-IN)
        │  final transcript
        ▼
POST /api/parse ── rule-based parser (app/parser.py)
        │            Telugu, Hindi and English number words, units,
        │            commands, item names in three scripts, fuzzy matching,
        │            confidence for each item
        │  actions: add, change, remove, confirm, set_final, done, payment…
        ▼
Bill logic in the browser (app/static/bill.js)
        │  "done"
        ▼
POST /api/bills ── SQLite (only final bills are saved)
        ▼
Receipt (the end-of-day report is a separate module)
```

- **Backend:** Python 3.12 and FastAPI, with SQLite in a Docker volume.
- **Front end:** plain HTML, CSS and JavaScript, with no build step.
- **Parser:** rule-based, so it runs without keys and gives the same answer every time. Confidence of 85% or more is added in green, 60 to 85% is added in orange, and below 60% isn't added.

## Separate feature: the end-of-day report

The end-of-day report ("Today's sales") is kept as its own module, `report.py`, outside this repo's main code. Without it, Bolo bills end to end. With it, the owner gets a Today's sales tab with totals, money by payment, what sold, khata to collect, sales by hour and every bill. It prints silently, reads aloud only when asked, and downloads a CSV.

It plugs in with one router and four small edits, all listed in the module's `MERGE.md`. `/api/config` returns `"report": true` once it's in.

## Settings

All optional. Copy `.env.example` to `.env` to change them.

| Variable | Default | What it does |
|---|---|---|
| `SHOP_NAME` | Sri Lakshmi Kirana | Name on the signboard and receipts |
| `HOST_PORT` | 8000 | Port on your computer |
| `APP_TIMEZONE` | Asia/Kolkata | Bill times and what counts as "today" |
| `ANTHROPIC_API_KEY` | not set | Turns on an AI fallback for lists the parser can't read. AI guesses are always added in orange. Without a key the header shows "AI parsing: key not set" |
| `AI_MODEL` | claude-haiku-5-5 | Model used by the AI fallback |

## Tests

```bash
docker compose run --rm bolo pytest -q      # parser and API tests
node tests/bill.test.js                     # bill logic, if you have Node
```

## Deploying a live link (optional)

Any host that runs a Dockerfile works. The container listens on `$PORT` if the host sets it, otherwise 8000. The page must be served over **HTTPS**, because browsers only allow the microphone on secure pages or on localhost.

## Third-party dependencies

| Dependency | Used for | Cost or risk |
|---|---|---|
| Chrome or Edge built-in speech recognition | Turning speech into text | Free and needs no key, but only works in Chromium browsers, needs internet, and audio is processed by the browser vendor's servers. Can be swapped for an Indian-language speech API |
| Google Fonts (Baloo 2, Baloo Tammudu 2, Hind, Hind Guntur) | Telugu, Hindi and Latin type | Free. Falls back to system fonts if unavailable |
| Anthropic API (optional) | AI fallback for hard-to-read lists | Paid per use. Off unless a key is set |

## Privacy

Bolo stores bills only, never audio. Speech is recognised by the browser, and only the text is sent to the Bolo server.

## Limits and what's next

This prototype covers counter billing for one shop. Next on the roadmap: daily-stock mode for vegetable and fruit vendors, several customers at once during rush hour, milk and newspaper delivery routes with WhatsApp confirmations, doorstep meter billing, WhatsApp and SMS bills with payment links, owner-only access to reports, a phone app with Bluetooth receipt printing, and more Indian languages.

## Project layout

```
app/
  main.py        API and static files
  parser.py      speech → bill actions
  catalog.py     sample price list with Telugu, Hindi and English names
  db.py          SQLite storage
  llm.py         optional AI fallback
  static/        index.html, styles.css, bill.js, app.js
tests/           parser, API and bill-logic tests
```
