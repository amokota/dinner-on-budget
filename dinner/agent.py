"""The model looks at the shelf, hands in a dinner, and gets the problems back until the dinner passes every rule."""
import json
import os
import urllib.request

from .check import care, check
from .foods import DIETS, F, KINDS

MODEL = os.environ.get("DINNER_MODEL", "qwen3.5:4b")
OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
TURNS = 14

ITEMS = dict(type="array", items=dict(type="object", required=["id", "packs"], properties=dict(id=dict(type="string"), packs=dict(type="number", description="how many packs; for loose goods, kilograms"))))
TOOLS = [
    dict(name="look_at_shelf", description="Packs and prices of ingredients in the shop today. Ask for several at once.",
         parameters=dict(type="object", required=["ingredients"], properties=dict(ingredients=dict(type="array", maxItems=10, items=dict(type="string", enum=sorted(F)))))),
    dict(name="cheapest_for", description="The cheapest ingredients that give everybody enough protein, starch or vegetable and fit the diet, with the packs to buy and what they cost. Use it only when money is tight.",
         parameters=dict(type="object", required=["kind"], properties=dict(kind=dict(type="string", enum=list(KINDS))))),
    dict(name="hand_in", description="Hand in the finished dinner. Rules are checked and problems come back.",
         parameters=dict(type="object", required=["dish", "items", "steps"], properties=dict(dish=dict(type="string"), items=ITEMS, steps=dict(type="array", items=dict(type="string"), description="3 to 6 short cooking steps that use every item")))),
]


def system():
    lists = "\n".join(f"{k}: {', '.join(n for n, f in F.items() if f['kind'] == k)}" for k in (*KINDS, "other"))
    return f"""You plan one real dinner from what a supermarket sells today.
Look at the shelf first: ask for 5 to 8 ingredients in one call. Then hand in a dinner that people would like to eat, for example a stew, a pasta or a pan dish.
Every dinner needs a protein, a starch and a vegetable, about {KINDS['protein']} g, {KINDS['starch']} g (potatoes 200 g) and {KINDS['vegetable']} g for each person, as bought.
Salt, pepper, oil, sugar, flour and water are at home. Buy nothing that the dish does not use. Stay within the budget.
If problems come back, fix all of them and hand in again. With money to spare, choose what tastes good, not what is cheapest. If the bill is too high, call cheapest_for or leave out something nobody needs.
Every message must be a tool call. Do not explain.

Ingredients you can ask for:
{lists}"""


def _ollama(messages, model):
    body = dict(model=model, messages=messages, tools=[dict(type="function", function=t) for t in TOOLS], stream=False, think=False,
                keep_alive="15m", options=dict(temperature=0, seed=1, num_ctx=8192, num_predict=700))
    r = urllib.request.urlopen(urllib.request.Request(OLLAMA + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=180)
    m = json.load(r)["message"]
    return m, [(c["function"]["name"], c["function"]["arguments"], None) for c in m.get("tool_calls") or []]


def _openai_style(messages, model):
    name, base = model.split("@", 1)
    body = dict(model=name, messages=messages, tools=[dict(type="function", function=t) for t in TOOLS], max_tokens=1500)
    head = {"Content-Type": "application/json", "Authorization": f"Bearer {os.environ.get('MODEL_API_KEY', '')}"}
    r = urllib.request.urlopen(urllib.request.Request(base.rstrip("/") + "/chat/completions", json.dumps(body).encode(), head), timeout=180)
    m = json.load(r)["choices"][0]["message"]
    return m, [(c["function"]["name"], json.loads(c["function"]["arguments"] or "{}"), c["id"]) for c in m.get("tool_calls") or []]


def talk(messages, model=None):
    model = model or MODEL
    return (_openai_style if "@" in model else _ollama)(messages, model)


def plan(shelf, people, budget, diet="anything", wish="", talk=talk, turns=TURNS):
    """Returns dict(ok, plan, bill, problems, log). The log shows every step the agent took."""
    if diet not in DIETS or not 1 <= people <= 12 or not 1 <= budget <= 500:
        raise ValueError("people 1 to 12, budget 1 to 500 EUR, diet one of: " + ", ".join(DIETS))
    least = [shelf.cheapest(kind, people, diet) for kind in KINDS]
    if not all(least) or sum(x[0]["cost"] for x in least) > budget:  # nothing a model could do about it
        why = (f"The cheapest possible dinner for {people} in this shop costs {sum(x[0]['cost'] for x in least):.2f} EUR: " + ", ".join(x[0]["ingredient"] for x in least) + ".") if all(least) else "This shop does not sell what this diet needs."
        return dict(ok=False, plan=None, bill=None, problems=[why], log=[])
    ask = f"Dinner for {people} {'person' if people == 1 else 'people'}. Budget: {budget:g} EUR. Diet: {diet}." + (f" Wish: {wish[:200]}" if wish else "")
    messages, log, last = [dict(role="system", content=system()), dict(role="user", content=ask)], [], None
    asked = set()
    for left in range(turns, 0, -1):
        if left == 3 and not (log and log[-1]["did"] == "handed in"):
            messages.append(dict(role="user", content="Few turns are left. Call hand_in now with ids you have already seen."))
        said, calls = talk(messages)
        messages.append(said if calls else dict(role="assistant", content=(said.get("content") or "")[:300]))
        if not calls:
            log.append(dict(did="talked"))
            messages.append(dict(role="user", content="Do not explain. Call a tool now: look_at_shelf, cheapest_for or hand_in."))
            continue
        for name, args, call in calls:
            args = args if isinstance(args, dict) else {}
            if name == "look_at_shelf":
                foods = [str(f).strip().lower() for f in args.get("ingredients") or []][:12]
                new = [f for f in foods if f not in asked]
                asked.update(new)
                out = shelf.find(new) if new else dict(error="You have seen all of these. Use the ids from before and call hand_in.")
                if new:
                    log.append(dict(did="looked", foods=new))
            elif name == "cheapest_for" and args.get("kind") in KINDS:
                out = shelf.cheapest(args["kind"], people, diet)
                log.append(dict(did="compared", kind=args["kind"], found=[x["ingredient"] for x in out]))
            elif name == "hand_in":
                problems, bill = check(args, shelf, people, budget, diet)
                last = dict(ok=not problems, plan=dict(dish=str(args.get("dish", "")), steps=[str(s) for s in args.get("steps") or []]), bill=bill, problems=problems)
                log.append(dict(did="handed in", dish=last["plan"]["dish"], total=bill["total"], problems=problems))
                if not problems:
                    return dict(last, care=care(bill["items"]), log=log)
                out = dict(problems=problems)
            else:
                out = dict(error="unknown tool")
            messages.append(dict(role="tool", content=json.dumps(out, ensure_ascii=False), **(dict(tool_call_id=call) if call else dict(tool_name=name))))
    return dict(last or dict(ok=False, plan=None, bill=None, problems=["The model never handed in a dinner."]), log=log)
