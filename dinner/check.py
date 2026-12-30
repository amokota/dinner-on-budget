"""The rules a dinner must pass. Prices, weights and diet come from the shelf, never from the model."""
import re

from .foods import AS_BOUGHT, DIETS, F, KINDS, MOST

# what a cook may call it in the steps
ALSO = dict({f: "pasta" for f in ("spaghetti", "penne", "fusilli", "macaroni")}, **{f: "cheese" for f in ("feta", "mozzarella", "gouda", "hard cheese", "cottage cheese")},
            **{f: "meat" for f in ("ground beef", "ground mixed meat", "ground turkey", "pork neck")}, hake="fish", salmon="fish")

# words in the steps that stand for one of several foods
NAMED = dict({"chicken breast": "chicken", "chicken legs": "chicken", "ground beef": "beef", "ground turkey": "turkey", "turkey breast": "turkey", "pork neck": "pork", "tuna in can": "tuna", "tomato puree": "tomatoes",
              "canned tomatoes": "tomatoes", "tomato paste": "tomatoes", "hard cheese": "cheese", "cottage cheese": "cheese", "sour cream": "cream", "cooking cream": "cream", "corn tortillas": "tortillas", "flour tortillas": "tortillas"})


def care(bill):
    """What the cook must know whatever the model wrote in the steps."""
    foods, out = {b["food"] for b in bill}, []
    if "beans" in foods:
        out.append("If the beans are dried, soak them overnight, pour the water away, boil them hard for at least 10 minutes and cook them until soft. The steps may be too short for that. Undercooked beans make you ill.")
    if any(w in f for f in foods for w in ("chicken", "turkey", "ground", "pork")):
        out.append("Cook the meat until it is no longer pink inside, however long the steps say.")
    return out


def check(plan, shelf, people, budget, diet="anything"):
    """Returns (problems, bill). An empty list of problems means the dinner can be cooked, paid and eaten."""
    problems, bill, total, got = [], [], 0.0, dict.fromkeys(KINDS, 0.0)
    food_grams, bought = 0.0, {}
    for it in plan.get("items") or []:
        p = shelf.by_id.get(str(it.get("id")))
        if not p:
            problems.append(f"There is no product with id {it.get('id')}. Use ids from look_at_shelf.")
            continue
        try:
            n = float(it.get("packs"))
        except (TypeError, ValueError):
            n = 0
        if n <= 0 or n > 20 or (n != int(n) and not p["loose"]):
            problems.append(f"{p['food']}: packs must be a whole number, 1 or more.")
            continue
        if p["id"] in bought:
            problems.append(f"{p['food']} is listed twice.")
            continue
        food, kind = p["food"], F[p["food"]]["kind"]
        bought[p["id"]] = food
        cost, weight = round(n * p["price"], 2), n * p["grams"]
        total += cost
        bill.append(dict(p, packs=n, cost=cost))
        for tag in F[food]["tags"] & DIETS[diet]:
            problems.append(f"{food} contains {tag}, which is not allowed ({diet}). Take something else.")
        if kind in got:
            # potatoes weigh more than rice for the same meal, so each food counts against its own need
            got[kind] += weight / AS_BOUGHT.get(food, KINDS[kind])
            food_grams += min(weight, 1.2 * people * AS_BOUGHT.get(food, KINDS[kind]))  # the rest of a big pack stays for later
    for kind, portions in got.items():
        if portions < 0.95 * people:
            short = people - portions
            have = next((b for b in bill if F[b["food"]]["kind"] == kind), None)
            more = f"{short * AS_BOUGHT.get(have['food'], KINDS[kind]):.0f} g more {have['food']} (raise packs), or " if have else ""
            problems.append(f"Not enough {kind}: enough for {portions:.1f} of {people} people. Add {more}{short * KINDS[kind]:.0f} g of another {kind}.")
    if food_grams > MOST * people * 1.5:
        problems.append("Far too much food for these people.")
    if total > budget + 1e-9:
        prices = ", ".join(f"{b['food']} {b['cost']:.2f}" for b in sorted(bill, key=lambda b: -b["cost"]))
        problems.append(f"The bill is {total:.2f} EUR, over the budget of {budget:g} EUR. You pay: {prices}.")
    words = (" ".join(plan.get("steps") or []) + " ").lower()
    for food in set(bought.values()):
        if not any(w in words for w in (food.split()[-1][:5], food.split()[0][:5], ALSO.get(food, food))):
            problems.append(f"You buy {food} but no step uses it. Leave it out or cook it.")
    for food in F:  # nobody can cook with what was not bought
        name = NAMED.get(food, food)
        word = "(?:peppers|bell pepper)" if food == "peppers" else re.escape(name.rstrip("s")) + "(?:e?s)?"  # pepper is a spice
        if re.search(rf"\b{word}\b", words) and not any(name in (b, *b.split(), ALSO.get(b)) for b in bought.values()):
            problems.append(f"The steps use {name}, but you do not buy any. Leave it out of the steps or buy it.")
    title = str(plan.get("dish") or "").lower()
    for food in F:
        word = food.split()[-1].rstrip("s")
        if re.search(rf"\b{re.escape(food)}\b", title) and not any(word in b for b in bought.values()):
            problems.append(f"The dish is called after {food}, but you do not buy any. Change the name or buy it.")
    if len(plan.get("steps") or []) < 2:
        problems.append("Write at least 2 cooking steps.")
    return problems, dict(items=bill, total=round(total, 2))
