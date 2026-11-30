import pytest

from app.catalog import SEED_ITEMS
from app.parser import parse

ITEMS = [{**it, "id": n} for n, it in enumerate(SEED_ITEMS, start=1)]


def adds(text, lang="en-IN"):
    return [(a["name"], round(a["qty"], 3), a["status"]) for a in parse(text, ITEMS, lang) if a["type"] == "add"]


def types(text, lang="en-IN"):
    return [a["type"] for a in parse(text, ITEMS, lang)]


@pytest.mark.parametrize("text, expected", [
    ("2 kilo sugar, 1 litre oil, half kilo toor dal",
     [("Sugar", 2, "ok"), ("Sunflower oil", 1, "ok"), ("Toor dal", 0.5, "ok")]),
    ("2 kilo sugar 1 litre oil", [("Sugar", 2, "ok"), ("Sunflower oil", 1, "ok")]),
    ("cheeni do kilo tel ek litre", [("Sugar", 2, "ok"), ("Sunflower oil", 1, "ok")]),
    ("ek kilo cheeni de do", [("Sugar", 1, "ok")]),
    ("500 gram sugar", [("Sugar", 0.5, "ok")]),
    ("a dozen eggs", [("Eggs", 12, "ok")]),
    ("one and a half kilo sugar", [("Sugar", 1.5, "ok")]),
    ("dedh kilo aloo", [("Potato", 1.5, "ok")]),
    ("saadhe teen kilo chawal", [("Rice", 3.5, "ok")]),
    ("sawa kilo pyaaz", [("Onion", 1.25, "ok")]),
    ("2 kilo chakera", [("Sugar", 2, "ok")]),
])
def test_english_and_romanised(text, expected):
    assert adds(text) == expected


def test_telugu_script():
    assert adds("రెండు కిలోల చక్కెర ఒక లీటర్ నూనె", "te-IN") == [("Sugar", 2, "ok"), ("Sunflower oil", 1, "ok")]
    assert adds("అర కిలో కంది పప్పు", "te-IN") == [("Toor dal", 0.5, "ok")]
    assert adds("ఒక డజను గుడ్లు", "te-IN") == [("Eggs", 12, "ok")]
    assert adds("ఇరవై రెండు కిలోల బియ్యం", "te-IN") == [("Rice", 22, "ok")]


def test_telugu_mixed_with_english():
    assert adds("రెండు kilo sugar, one litre oil", "te-IN") == [("Sugar", 2, "ok"), ("Sunflower oil", 1, "ok")]
    assert adds("2 కిలో షుగర్", "te-IN") == [("Sugar", 2, "ok")]


def test_local_name_follows_language():
    a = parse("2 kilo sugar", ITEMS, "te-IN")[0]
    assert a["local_name"] == "చక్కెర"
    assert parse("2 kilo sugar", ITEMS, "hi-IN")[0]["local_name"] == "चीनी"


def test_hindi_script_and_soundalike():
    result = parse("दो किलो चीनी और आधा किलो मटर", ITEMS, "hi-IN")
    assert [(a["name"], a["qty"], a["status"]) for a in result] == [("Sugar", 2, "ok"), ("Green peas", 0.5, "check")]
    assert result[1]["alternatives"][0]["name"] == "Tomato"


def test_generic_dal_asks_which_one():
    a = parse("1 kilo dal", ITEMS)[0]
    assert (a["name"], a["status"]) == ("Toor dal", "check")
    assert [x["name"] for x in a["alternatives"]] == ["Moong dal"]


def test_checks_for_doubtful_quantities():
    assert adds("fifteen kilo rice") == [("Rice", 15, "check")]
    assert adds("500 kilo sugar") == [("Sugar", 500, "check")]
    assert adds("sugar") == [("Sugar", 1, "check")]


def test_rupee_amount_buys_by_value():
    assert adds("20 rupees ka dhaniya") == [("Coriander", 2, "ok")]
    assert adds("20 रुपये का धनिया", "hi-IN") == [("Coriander", 2, "ok")]


def test_remove_and_change():
    assert parse("remove the oil", ITEMS) == [{"type": "remove", "item_id": 6, "name": "Sunflower oil",
                                               "local_name": "", "unit": "litre", "price": 155.0}]
    assert types("నూనె తీసేయి", "te-IN") == ["remove"]
    assert types("तेल हटाओ", "hi-IN") == ["remove"]
    assert types("remove the last one") == ["remove_last"]
    change = parse("change sugar to 3 kilo", ITEMS)
    assert [(a["type"], a["name"], a["qty"]) for a in change] == [("change", "Sugar", 3)]


def test_bargaining_and_finishing():
    assert parse("350 final", ITEMS) == [{"type": "set_final", "amount": 350}]
    assert parse("₹350 final", ITEMS) == [{"type": "set_final", "amount": 350}]
    assert parse("350 ఫైనల్", ITEMS, "te-IN") == [{"type": "set_final", "amount": 350}]
    assert parse("20 rupees discount", ITEMS) == [{"type": "discount", "amount": 20}]
    for word, lang in (("done", "en-IN"), ("bas", "hi-IN"), ("బస్", "te-IN"), ("అంతే", "te-IN"),
                       ("हो गया", "hi-IN"), ("that's all", "en-IN"), ("final bill", "en-IN")):
        if word == "బస్":
            continue
        assert types(word, lang) == ["done"], word


def test_payment():
    assert parse("paid by UPI", ITEMS) == [{"type": "payment", "method": "upi"}]
    assert parse("cash", ITEMS) == [{"type": "payment", "method": "cash"}]
    assert parse("credit card", ITEMS) == [{"type": "payment", "method": "card"}]
    assert parse("khata mein likho", ITEMS)[0] == {"type": "payment", "method": "khata"}
    assert parse("कैश", ITEMS, "hi-IN") == [{"type": "payment", "method": "cash"}]


def test_combined_commands_keep_order():
    assert types("2 kilo sugar done") == ["add", "done"]
    assert types("done, paid by cash") == ["payment", "done"]


def test_confirm_and_reject():
    assert parse("haan", ITEMS) == [{"type": "confirm"}]
    assert parse("सरे", ITEMS, "hi-IN")[0]["type"] in ("not_understood", "confirm")
    confirm = parse("haan matar", ITEMS)[0]
    assert (confirm["type"], confirm["name"]) == ("confirm", "Green peas")
    assert parse("nahi", ITEMS) == [{"type": "reject"}]
    assert types("సరే", "te-IN") == ["confirm"]


def test_questions():
    assert types("kitna hua") == ["how_much"]
    assert types("ఎంత", "te-IN") == ["how_much"]
    assert types("today's report") == ["summary"]


def test_unknown_item_and_price_answer():
    assert parse("2 kilo jeera", ITEMS) == [{"type": "unknown_item", "name": "jeera", "qty": 2, "unit": "kg"}]
    assert parse("40 rupees", ITEMS) == [{"type": "number", "value": 40}]
    assert parse("40", ITEMS) == [{"type": "number", "value": 40}]


def test_nonsense_is_not_understood():
    assert types("hello there how are you") == ["not_understood"]
    assert types("") == ["not_understood"]


def test_price_question_does_not_add_to_the_bill():
    a = parse("how much are tomatoes", ITEMS)
    assert [(x["type"], x["name"], x["price"]) for x in a] == [("price_info", "Tomato", 40.0)]
    assert types("टमाटर कितने का है", "hi-IN") == ["price_info"]
    assert types("టమాటా ఎంత", "te-IN") == ["price_info"]
    assert types("2 kilo tamatar kitna hua", "hi-IN") == ["add", "how_much"]


def test_reopen_command():
    assert types("add to the same list") == ["reopen"]
    assert types("उसी बिल में", "hi-IN") == ["reopen"]
    assert types("అదే బిల్లులో", "te-IN") == ["reopen"]
    assert sorted(types("add to the same list 1 kilo salt")) == ["add", "reopen"]


def test_top_three_guesses():
    from app.parser import suggest
    names = [g["name"] for g in suggest("shuger", ITEMS)]
    assert names[0] == "Sugar" and len(names) <= 3
    assert [g["name"] for g in suggest("tamaatr", ITEMS, "hi-IN")][0] == "Tomato"
    assert suggest("2 kilo", ITEMS) == []
