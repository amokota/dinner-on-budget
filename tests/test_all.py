import json

import pytest

from dinner import agent
from dinner.check import care, check
from dinner.foods import DIETS, F, KINDS, grams, ingredient, sold
from dinner.shelf import Shelf


@pytest.mark.parametrize("name,food", [
    ("PILEĆI FILE OBIT. PAK. /kg", "chicken breast"), ("PILEĆI ZABATAK 500g", "chicken legs"), ("PILEĆI FILE ZABATKA CEKIN 500g", "chicken legs"), ("KLC.Leća crvena 500g", "lentils"), ("RAJČICA PASIRANA 500 g PODRAVK", "tomato puree"),
    ("TJ. SPAGETTI 400 g T!", "spaghetti"), ("LUK BIJELI (ČEŠNJAK) RFS", "garlic"), ("JAJA M RAZRED 10/1 LUNETA", "eggs"), ("OSLIĆ FILET LEDO 500 g", "hake"), ("KRUMPIR 2.5/1 LIČKI", "potatoes")])
def test_real_ingredients_are_known(name, food):
    assert ingredient(name) == food


@pytest.mark.parametrize("name", ["FLIPS PILETINA 70 g CLIPSY", "WHISKAS SM JUNIOR PILETINA 300g", "LOSOS - SVJEŽA GLAVA", "KUS KUS PILETINA I POVRĆE 250g", "NJOKI RAJČ&MOZZAREL 500g", "Gnječilo za krumpir", "KUKURUZ KOKIČAR 400g",
                                  "Čokoladna jaja", "TJESTENINA S TUNOM", "GRAH S KOBASIC.400 g", "KLC.Rajčica juice 100% 1 l", "SALATA S PILETINOM"])
def test_traps_are_not(name):
    assert ingredient(name) is None


def test_weights():
    assert grams("RIŽA 800g T!", "kom", "0,800", "rice") == 800 and grams("MLIJEKO 1,5 L PET", "kom", "", "milk") == 1500
    assert grams("RIŽA vrećica 4x100 g", "kom", "", "rice") == 400 and grams("MRKVA", "kg", "1,000", "carrots") == 1000
    assert grams("JAJA L 10/1", "kom", "10,000", "eggs") == 550 and grams("PORILUK", "kom", "", "leek") == 0


P = lambda i, food, g, price, loose=False: dict(id=i, name=food.upper(), food=food, grams=g, price=price, loose=loose)
SHELF = Shelf([P("r", "rice", 500, 1.2), P("c", "chicken breast", 1000, 6.0, True), P("l", "lentils", 500, 1.5), P("t", "canned tomatoes", 400, .9), P("m", "sour cream", 200, .8), P("s", "spaghetti", 500, 1.0), P("k", "potatoes", 1000, 1.0, True)])


NAMES = dict(r="rice-1", c="chicken-breast-1", l="lentils-1", t="canned-tomatoes-1", m="sour-cream-1", s="spaghetti-1", k="potatoes-1")


def meal(*items, steps=None):
    steps = steps or ("Get a pot.", "Cook " + ", ".join(NAMES.get(i, i).rsplit("-", 1)[0].replace("-", " ") for i, _ in items) + ".")
    return dict(dish="x", items=[dict(id=NAMES.get(i, i), packs=n) for i, n in items], steps=list(steps))


def test_a_good_dinner_passes_with_the_shop_price():
    problems, bill = check(meal(("r", 1), ("l", 1), ("t", 1)), SHELF, 4, 4)
    assert problems == [] and bill["total"] == 3.6


@pytest.mark.parametrize("plan,people,budget,diet,word", [
    (meal(("r", 1), ("l", 1), ("t", 1)), 4, 3.5, "anything", "over the budget"), (meal(("r", 1), ("c", .5), ("t", 1)), 4, 9, "vegetarian", "contains meat"), (meal(("r", 1), ("l", 1), ("t", 1), ("m", 1)), 4, 9, "vegan", "contains dairy"),
    (meal(("s", 1), ("l", 1), ("t", 1)), 4, 9, "no gluten", "contains gluten"), (meal(("r", 1), ("l", 1)), 2, 9, "anything", "Not enough vegetable"), (meal(("k", .3), ("l", 1), ("t", 1)), 3, 9, "anything", "Not enough starch"),
    (meal(("r", 1), ("l", 1), ("t", 1), ("zz", 1)), 2, 9, "anything", "no product"), (meal(("r", 1.5), ("l", 1), ("t", 1)), 2, 9, "anything", "whole number"), (meal(("r", 1), ("l", 1), ("t", 1), ("t", 1)), 2, 9, "anything", "twice"),
    (meal(("r", 1), ("l", 1), ("t", 1), steps=("Cook the rice.", "Add tomatoes.")), 2, 9, "anything", "no step uses"), (meal(("r", -1), ("l", 1), ("t", 1)), 2, 9, "anything", "whole number"), ({}, 2, 9, "anything", "Not enough")])
def test_every_rule_catches_its_mistake(plan, people, budget, diet, word):
    assert any(word in p for p in check(plan, SHELF, people, budget, diet)[0])


def script(*turns):
    it, seen = iter(turns), []

    def talk(messages):
        seen.append(list(messages))
        calls = next(it)
        return dict(role="assistant", content=""), calls
    return talk, seen


def test_agent_gets_the_problem_back_and_repairs_it():
    good = meal(("r", 1), ("l", 1), ("t", 1))
    talk, seen = script([("look_at_shelf", dict(ingredients=["Rice", "gold"]), None)], [], [("hand_in", meal(("r", 1), ("l", 1)), None)], [("hand_in", good, None)])
    r = agent.plan(SHELF, 3, 5, talk=talk)
    assert r["ok"] and [x["did"] for x in r["log"]] == ["looked", "talked", "handed in", "handed in"]
    assert "not a known ingredient" in seen[1][-1]["content"] and "Not enough vegetable" in seen[3][-1]["content"]


def test_agent_never_passes_off_a_bad_dinner():
    talk, _ = script(*[[("hand_in", meal(("r", 1)), None)]] * 14)
    r = agent.plan(SHELF, 3, 5, talk=talk)
    assert not r["ok"] and r["problems"]
    talk, _ = script(*[[("fly", "nonsense", None)]] * 14)
    assert agent.plan(SHELF, 3, 5, talk=talk)["plan"] is None
    with pytest.raises(ValueError):
        agent.plan(SHELF, 0, 5)


def test_shelf_offers_the_cheapest():
    s = Shelf([P("a", "rice", 500, 2), P("b", "rice", 1000, 3), P("c", "rice", 500, 1.8), P("d", "rice", 200, 1.9)])
    assert {s.by_id[i["id"]]["code"] for i in s.find(["rice"])["rice"]} == {"c", "d", "b"} and "rice-1" in s.by_id
    assert s.find(["rice", "tofu"])["tofu"] == "not sold here"


def test_every_ingredient_has_a_kind_and_known_tags():
    known = set().union(*DIETS.values())
    assert all(f["kind"] in (*KINDS, "other") and f["tags"] <= known for f in F.values())


def test_cheapest_feeds_everyone_and_keeps_the_diet():
    c = SHELF.cheapest("protein", 4, "vegetarian")
    assert [x["ingredient"] for x in c] == ["lentils"] and c[0]["packs"] == 1 and c[0]["cost"] == 1.5
    potatoes = next(x for x in SHELF.cheapest("starch", 4) if x["ingredient"] == "potatoes")
    assert potatoes["packs"] >= .8 and not check(meal(("k", potatoes["packs"]), ("l", 1), ("t", 1)), SHELF, 4, 9)[0]


def test_agent_is_not_sent_the_same_shelf_twice():
    look = [("look_at_shelf", dict(ingredients=["rice"]), None)]
    talk, seen = script(look, look, [("hand_in", meal(("r", 1), ("l", 1), ("t", 1)), None)])
    r = agent.plan(SHELF, 3, 5, talk=talk)
    assert r["ok"] and "seen all of these" in seen[2][-1]["content"] and [x["did"] for x in r["log"]] == ["looked", "handed in"]


def test_a_shortage_is_told_in_the_food_already_chosen():
    p = check(meal(("k", .4), ("l", 1), ("t", 1)), SHELF, 4, 9)[0]
    assert any("g more potatoes" in x for x in p)


def test_the_name_of_the_dish_must_be_true():
    good = meal(("r", 1), ("l", 1), ("t", 1))
    assert any("called after mushrooms" in p for p in check(dict(good, dish="Lentils with mushrooms"), SHELF, 3, 5)[0])
    assert check(dict(good, dish="Lentils with rice and tomatoes"), SHELF, 3, 5)[0] == []


def test_a_cook_may_say_pasta():
    assert check(meal(("s", 1), ("l", 1), ("t", 1), steps=("Boil the pasta.", "Add lentils and tomatoes.")), SHELF, 2, 9)[0] == []


def test_a_pack_is_not_sold_by_the_spoon():
    assert sold("MRKVA", "kg", "1,000", "carrots") == (1000, True, 1)
    assert sold("PALENTA MAXI 540g VR FRANCK", "kg", "", "polenta") is None
    assert sold("PUREĆA PRSA VAKUM CCA 800 g", "kg", "", "turkey breast") == (800, False, .8)
    assert sold("SIR GOUDA CCA 3 kg PRESIDENT", "kg", "", "gouda") == (1000, True, 1)
    assert sold("RIŽA 800g T!", "kom", "0,800", "rice") == (800, False, 1)


def test_an_impossible_budget_is_answered_without_the_model():
    r = agent.plan(SHELF, 4, 2, talk=None)
    assert not r["ok"] and "cheapest possible dinner for 4" in r["problems"][0] and r["log"] == []


def test_steps_may_not_use_what_was_not_bought():
    plan = meal(("r", 1), ("l", 1), ("t", 1), steps=("Fry onions and garlic.", "Add rice, lentils and tomatoes.", "Season with pepper. Serve with crusty bread."))
    p = " ".join(check(plan, SHELF, 3, 5, "no gluten")[0])
    assert "use onions" in p and "use garlic" in p and "use bread" in p and "use tomatoes" not in p and "use peppers" not in p


def test_potato_bread_is_not_a_potato_and_water_is_not_food():
    assert ingredient("KRUMPIROV KRUH 400 G") is None and ingredient("KRUMPIR 5 kg") == "potatoes"
    assert grams("KLC.Leća smeđa 400 g/260 g", "kom", "", "lentils") == 260 and grams("RAJČICA PELAT 400/240 g", "kom", "", "canned tomatoes") == 240


def test_dried_beans_always_come_with_a_warning():
    assert "boil them hard" in care([dict(food="beans")])[0] and care([dict(food="rice")]) == [] and "pink" in care([dict(food="chicken legs")])[0]
