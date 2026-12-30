"""Today's shelf of one shop: python -m dinner.shelf [YYYY-MM-DD]. Croatian chains must publish their prices every day;
cijene.dev collects them. Only the needed parts of the day's file are downloaded (about 10 MB)."""
import csv
import io
import json
import sys
from datetime import date, timedelta
from pathlib import Path

from .foods import AS_BOUGHT, DIETS, F, KINDS, ingredient, sold

STORES = {"konzum": "0005", "tommy": "10100", "plodine": "001", "kaufland": "1030"}
FILE = Path("data/shelf.json")


def fetch(day=None):
    from .remote_zip import open_day
    days = [day] if day else [str(date.today() - timedelta(i)) for i in range(4)]
    for d in days:
        try:
            z = open_day(d)
            break
        except OSError:
            z = None
    if z is None:
        sys.exit(f"no prices found for {days}")
    out = {"day": d, "stores": {}}
    for chain, store in STORES.items():
        names = {}
        with z.open(f"{chain}/products.csv") as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf8")):
                food = ingredient(r["name"])
                pack = food and sold(r["name"], r["unit"], r["quantity"], food)
                if pack and 40 <= pack[0] <= 3000:  # heavier packs are for restaurants
                    names[r["product_id"]] = (r["name"].strip(), food, *pack)
        items = []
        with z.open(f"{chain}/prices.csv") as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf8")):
                if r["store_id"] == store and r["product_id"] in names:
                    price = float(r["special_price"] or r["price"] or 0)
                    if price > 0:
                        n, food, g, loose, factor = names[r["product_id"]]
                        items.append(dict(id=f"{chain[0]}{r['product_id']}", name=n, food=food, grams=round(g), loose=loose, price=round(price * factor, 2)))
                elif r["store_id"] > store:
                    break
        out["stores"][chain] = items
        print(chain, len(items), "packs of", len({i["food"] for i in items}), "ingredients")
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(out, ensure_ascii=False), encoding="utf8")


class Shelf:
    def __init__(self, items):
        """Packs get names such as "beans-2" for an id: a small model mixes up long numbers, but not these."""
        self.by_food = {}
        for i in sorted(items, key=lambda i: i["price"] / i["grams"]):
            packs = self.by_food.setdefault(i["food"], [])
            packs.append(dict(i, code=i["id"], id=f"{i['food'].replace(' ', '-')}-{len(packs) + 1}"))
        self.by_id = {i["id"]: i for packs in self.by_food.values() for i in packs}

    @classmethod
    def load(cls, store):
        return cls(json.loads(FILE.read_text(encoding="utf8"))["stores"][store])

    def cheapest(self, kind, people, diet="anything", n=6):
        """The ingredients of one kind that feed these people for the least money."""
        out = []
        for food, packs in self.by_food.items():
            if F[food]["kind"] != kind or F[food]["tags"] & DIETS[diet]:
                continue
            need = AS_BOUGHT.get(food, KINDS[kind]) * people
            take = lambda p: round(need / p["grams"] + .005, 2) if p["loose"] else int(-(-need // p["grams"]))
            p = min(packs, key=lambda p: take(p) * p["price"])
            out.append(dict(ingredient=food, id=p["id"], name=p["name"], packs=take(p), cost=round(take(p) * p["price"], 2)))
        return sorted(out, key=lambda x: x["cost"])[:n]

    def find(self, foods, n=3):
        """The smallest bills first: the cheapest pack, and the best price per kilo."""
        out = {}
        for f in foods:
            packs = self.by_food.get(f)
            if not packs:
                out[f] = "not sold here" if f in F else "not a known ingredient"
                continue
            a = sorted(packs, key=lambda i: i["price"])[:n - 1] + sorted(packs, key=lambda i: i["price"] / i["grams"])[:1]
            out[f] = [dict(id=i["id"], name=i["name"], grams=i["grams"], price=i["price"], **({"sold": "loose, price per kg, packs = kilograms"} if i["loose"] else {})) for i in {x["id"]: x for x in a}.values()]
        return out


if __name__ == "__main__":
    fetch(*sys.argv[1:])
