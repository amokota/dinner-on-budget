"""40 dinner requests on real shelves: how often is the dinner cookable, affordable and allowed?

    python evaluate.py          # the agent
    python evaluate.py alone    # the same model without tools, for comparison
"""
import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dinner import agent
from dinner.check import check
from dinner.foods import DIETS, F, KINDS
from dinner.shelf import STORES, Shelf

WISHES = ["", "", "something warm", "a soup", "quick to make", "with rice", "with pasta", "with potatoes", "no onions please", "children should like it"]


def cheapest(shelf, people, diet):
    """Smallest bill for a protein, a starch and a vegetable in the right amount."""
    return sum(shelf.cheapest(kind, people, diet)[0]["cost"] for kind in KINDS)


def requests(n=40, seed=2026):
    rng, out = random.Random(seed), []
    shelves = {s: Shelf.load(s) for s in STORES}
    while len(out) < n:
        people, diet, store = rng.randint(1, 6), rng.choice(list(DIETS)), rng.choice(list(STORES))
        budget = round(rng.uniform(1.4, 3.5) * (cheapest(shelves[store], people, diet) + 1))
        out.append(dict(people=people, budget=max(budget, 3), diet=diet, store=store, wish=rng.choice(WISHES)))
    return out, shelves


def run_agent(r, shelf):
    t = time.time()
    a = agent.plan(shelf, r["people"], r["budget"], r["diet"], r["wish"])
    tries = [x for x in a["log"] if x["did"] == "handed in"]
    return dict(r, ok=a["ok"], first_try=bool(tries) and not tries[0]["problems"], tries=len(tries), seconds=round(time.time() - t, 1), dish=a["plan"] and a["plan"]["dish"],
                total=a["bill"] and a["bill"]["total"], items=[(i["food"], i["name"], i["packs"], i["cost"]) for i in (a["bill"] or {}).get("items", [])], steps=a["plan"] and a["plan"]["steps"], problems=a["problems"], log=a["log"])


def run_alone(r, shelf):
    """No shelf, no check: the model names ingredients, grams and the bill it expects. Code then buys the cheapest fitting packs."""
    body = dict(model=agent.MODEL, stream=False, think=False, keep_alive="15m", options=dict(temperature=0, seed=1, num_ctx=8192, num_predict=900), format=dict(
        type="object", required=["dish", "items", "steps", "bill"], properties=dict(dish=dict(type="string"), items=dict(type="array", items=dict(type="object", required=["ingredient", "grams"], properties=dict(ingredient=dict(type="string", enum=sorted(F)), grams=dict(type="number")))),
        steps=dict(type="array", items=dict(type="string")), bill=dict(type="number", description="what these packs cost in a Croatian supermarket, EUR"))),
        messages=[dict(role="system", content=agent.system()), dict(role="user", content=f"Dinner for {r['people']}. Budget: {r['budget']} EUR. Diet: {r['diet']}. Wish: {r['wish'] or 'none'}. You cannot look at the shelf. Answer in JSON at once: dish, ingredients with grams to buy, steps, and the bill you expect.")])
    import urllib.request
    m = json.load(urllib.request.urlopen(urllib.request.Request(agent.OLLAMA + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=180))["message"]["content"]
    try:
        a = json.loads(m)
    except ValueError:
        return dict(r, ok=False, problems=["answer was not complete"])
    items, missing = {}, []
    for i in a["items"]:
        packs = shelf.by_food.get(i["ingredient"])
        if not packs or i["grams"] <= 0:
            missing.append(i["ingredient"])
            continue
        cost = lambda p: p["price"] * i["grams"] / p["grams"] if p["loose"] else p["price"] * -(-i["grams"] // p["grams"])
        p = min(packs, key=cost)
        items[p["id"]] = dict(id=p["id"], packs=round(i["grams"] / p["grams"], 2) if p["loose"] else int(-(-i["grams"] // p["grams"])))
    problems, bill = check(dict(a, items=list(items.values())), shelf, r["people"], r["budget"], r["diet"])
    return dict(r, ok=not problems and not missing, problems=problems + [f"{x} is not sold" for x in missing], dish=a["dish"], total=bill["total"], thought=a["bill"])


if __name__ == "__main__":
    name = "alone" if "alone" in sys.argv else "agent"
    n = next((int(x) for x in sys.argv[1:] if x.isdigit()), 40)
    R, shelves = requests(seed=12 if "tune" in sys.argv else 2029)
    f = run_alone if name == "alone" else run_agent
    out = []
    with ThreadPoolExecutor(2) as ex:
        for r in ex.map(lambda r: f(r, shelves[r["store"]]), R[:n]):
            out.append(r)
            print("ok " if r["ok"] else "NO ", r["people"], r["diet"], r["store"], r.get("wish"), "|", r.get("dish"), r.get("total"), "of", r["budget"], r["problems"][:2], r.get("tries", ""), r.get("seconds", ""), flush=True)
    s = dict(model=agent.MODEL, requests=len(out), passed=sum(r["ok"] for r in out))
    if name == "agent":
        t = sorted(r["seconds"] for r in out)
        s.update(passed_at_first_try=sum(r["first_try"] for r in out), median_seconds=t[len(t) // 2] / 2, slowest_seconds=t[-1] / 2)
    else:
        gap = sorted(abs(r["thought"] - r["total"]) / r["total"] for r in out if r.get("total"))
        s.update(median_error_of_the_guessed_bill=round(gap[len(gap) // 2], 2))
    print(s)
    Path("reports").mkdir(exist_ok=True)
    Path(f"reports/{name}{'_tune' * ('tune' in sys.argv)}.json").write_text(json.dumps(dict(summary=s, rows=out), ensure_ascii=False, indent=1), encoding="utf8")
