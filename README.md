# Dinner on Budget

"Dinner for four, 9 euros, no milk." An agent looks at what one supermarket sells today, plans a dinner and hands you the shopping list with the real bill. **Before you see it, code has checked every price, amount and diet rule.**

![A planned dinner with its bill](docs/screenshot.jpg)

A chatbot will happily plan a dinner "for about 8 euros". It has not seen the shelf. This one works with real packs and prices from four Croatian chains, which must publish their prices every day.

## How it works

The model (4B, on your own computer) has three tools:

| Tool | What it gives back |
|---|---|
| `look_at_shelf` | packs and prices of the ingredients it asks for |
| `cheapest_for` | the cheapest protein, starch or vegetable that feeds everybody and fits the diet |
| `hand_in` | nothing, if the dinner passes. Otherwise the list of problems, and the agent tries again |

`hand_in` checks, without a model:

- the bill, with whole packs unless the food is sold loose
- enough protein, starch and vegetable for each person (70 g, 60 g and 100 g as bought; 200 g for potatoes)
- the diet: vegan, vegetarian, no fish, no milk, no eggs or no gluten
- that every item is used in the steps, that the steps use nothing you did not buy, and that the dish is not named after something else

A budget that cannot work is answered at once, with the price of the cheapest possible dinner. Dried beans and raw meat always come with a fixed safety note, because the model has given 20 minutes for dried beans.

The page shows the whole path: what it looked at, what was sent back and why.

## Does it work?

40 random requests (1 to 6 people, seven diets, four shops, budgets from tight to easy), prices of 28 December 2026, `qwen3.5:4b` on an RTX 5050 with 8 GB:

| | Dinners that passed every check |
|---|---|
| The agent, with the problems sent back to it | **35 of 40** |
| The same runs, first hand-in only | 8 of 40 |
| The same model without shelf and without checks* | 4 of 40 |

The gain comes from the checker. The model's first plan is usually wrong, most often too little food, and it repairs the plan when it is told exactly what is missing. Half of the requests took less than 22 seconds, the slowest 50, with two running at the same time.

*Measured on another set of 40 requests of the same kind, on which the agent passed 34. The last run of this comparison did not finish. Without the shelf, the model's guess of its own bill was off by 38% in the median.

What the five failures were: not enough chicken for five people (twice), a bill of 6.45 for a budget of 6 euros, a stew without enough vegetables, and steps with onions that were not on the list. A dinner that fails is not shown as a plan.

I read the plans by hand during development and added rules for what I found: onions in the steps that nobody buys, potato bread counted as potatoes, half a packet of polenta. The 40 requests of the table were drawn after those rules were written. "Passed" means passed the checks. Nobody has cooked these dinners.

## Use it

```
pip install -r requirements.txt
ollama pull qwen3.5:4b
python -m dinner.shelf      # today's prices, about 10 MB
python -m dinner.server     # http://localhost:8782
```

Tests: `python -m pytest -q`. Measurements: `python evaluate.py` and `python evaluate.py alone`.

For another model set `DINNER_MODEL` to `NAME@https://host/v1` (OpenAI-style API with tools, key in `MODEL_API_KEY`). This route is written from the documentation and has not been run.

## Limits

- **With an allergy, read the label.** The diet check works from a dictionary of 72 ingredients and the product name. It does not know the ingredient list on the pack.
- It checks that a dinner can be bought and is enough. It does not check that it tastes good. **Do not trust the cooking times**, above all for beans and meat.
- Nutrition is a rule of thumb by weight, not dietary advice.
- Croatia only, because the shops there publish their prices. Prices come from the archive of [cijene.dev](https://cijene.dev).

## Related work

[FinAgent](https://arxiv.org/abs/2512.20991) plans household food with several agents and linear programming on supermarket prices. [ComboShoppingBench](https://arxiv.org/abs/2608.09282) tests agents on shopping baskets with coupons. Here the point is a small local model that is allowed to be wrong, and a checker that does not let it get away with it.
