"""What counts as an ingredient. The model may only buy things from this list, and the diet rules are read from it,
not from what the model says.

name: (kind, what it contains, pattern at the start of the shelf name without accents, grams of one piece if sold by piece)
"""
import re
import unicodedata

F = {}


def add(kind, tags, **names):
    for n, p in names.items():
        piece = 0
        if isinstance(p, tuple):
            p, piece = p
        F[n.replace("_", " ")] = dict(kind=kind, tags=set(tags.split()), look=re.compile(p), piece=piece)


add("protein", "meat", chicken_breast=r"(svjez\w+ )?pile\w+ (file(?!.*zabat)|prsa|odr\w*[ ./]*file)", chicken_legs=r"pile\w+ (batak|bat\b|bat/|zabat|karabat|file zabat)", ground_beef=r"((junec\w+|govedj?\w+) mljev|mljev\w+ (meso )?(june|gove))",
    ground_mixed_meat=r"(mij?jes\w*\.?|mjes\w*) ?mljev|mljev\w+ (meso )?(mij?es|mjes)", ground_turkey=r"pure\w+ mljev", turkey_breast=r"pure\w+ (file|prsa)", pork_neck=r"svinj\w+ (vrat|but|lopat|kare)", ham=r"sunka")
add("protein", "fish", hake=r"oslic(?! ala)", salmon=r"losos (file|filet|odrez|svjez)", sardines=r"srdel\w+ (svj|smrz|ocis)|sardin", tuna_in_can=r"(eva |rio mare )?tuna ", squid=r"lignj")
add("protein", "egg", eggs=(r"(svjez\w+ )?jaja\b(?=.*(10/1|6/1|10 ?kom|[mls]\b))", 55))
add("protein", "dairy", feta=r"(feta|sir feta|sir u salam)", mozzarella=r"mozzarel", cottage_cheese=r"(svjezi sir|sir svjezi)", gouda=r"(sir )?gouda", hard_cheese=r"sir (tvrdi|ribanac|parmez|grana)|parmezan|grana pad")
add("protein", "", lentils=r"leca", beans=r"grah (?!s |sa )", chickpeas=r"slanut", tofu=r"tofu (?!namaz|salama|hren|pan)", peas=r"grasak (?!i |- )")
add("starch", "", rice=r"riza ", potatoes=r"krumpir(?! kroket| salat| pire| njok)", polenta=r"palenta|kukuruzna krupica", buckwheat=r"heljd", quinoa=r"kvinoj|quinoa", corn_tortillas=r"tortil\w+ kukuruz")
add("starch", "gluten", spaghetti=r"(tj\w*\.? ?|tjestenina )?(\w+ )?s[p]a[g]et", penne=r"(tj\w*\.? ?|tjestenina )(\w+ )?penne", fusilli=r"(tj\w*\.? ?|tjestenina )(\w+ )?fusil", macaroni=r"(tj\w*\.? ?|tjestenina )(\w+ )?makar", couscous=r"kus ?-?kus|couscous", bread=r"kruh ", flour_tortillas=r"tortil\w+ (psen|wrap)", bulgur=r"bulgur")
add("starch", "gluten egg", gnocchi=r"njoki")
add("vegetable", "", onions=r"luk (zut|rukavac zut|crveni|ljub)|kapula", garlic=r"luk bijeli|cesnjak", carrots=r"mrkva", cabbage=r"kupus (?!kis|salat|rez)", sauerkraut=r"kupus kis", tomatoes=r"rajcica(?! pas| pelat| konc| sok| u |.*sus)", tomato_puree=r"(pasirana rajc|rajcica pas|passata)",
    canned_tomatoes=r"(rajcica pelat|pelat|rajcica (polpa|sjeck))", peppers=r"paprika (babura|crv|zuta|zel|sil|rog|mix|tricol)", courgette=r"tikvic", aubergine=r"patlid", broccoli=r"brokula", cauliflower=r"cvjetac", spinach=r"spinat", mushrooms=r"(sampinjon|gljiv\w+ samp)", cucumber=r"krastav\w+ (?!kis|kornis)",
    lettuce=r"(salata (kris|zel|endiv|ledenk|rimsk|glav|putar)|zelena salata)", green_beans=r"mahun", corn=r"kukuruz (secer|zrno|kok|u zr)", mixed_vegetables=r"(povrce (mjes|mix|za juhu|smrz)|mjes\w* povrc|francusko povrc)", leek=r"poriluk", beetroot=r"cikla")
add("other", "dairy", milk=r"(trajno |svjeze )?mlijeko (?!u prahu|za|sojin|cok)", sour_cream=r"vrhnje kis|kiselo vrh", cooking_cream=r"vrhnje za kuh", butter=r"maslac", yogurt=r"jogurt (tek|cvr|obic|grck|\d)")
add("other", "", coconut_milk=r"kokosovo mlij", lemons=(r"limun", 120), olives=r"maslin(?!ov)", mustard=r"senf", soy_sauce=r"(umak )?soja umak|umak (od )?soj", tomato_paste=r"(rajcica )?konc\w*\.? ?rajc|rajcica konc")

# never an ingredient, whatever the first words say
NOT = re.compile(r"cips|flips|zacin|bujon|kocka|\bjuha|umak za|gastro|pas[ae]\b|\bpse\b|mack|bebi|kasic|hipp|igrack|\bset\b|sjeme|kolac|torta|sladoled|cokol|kreker|grick|nadjev|punjen|panir|pohan|pastet|namaz|gotov|salama|hrenov|kobas|cevap|burger|dimlj|susen|prah|aroma|\bsok|marinir|premaz|kokicar|kokice|prokulic\w* i |salata od|juice|stapi|stick|pommes|peciv|heljdin\w* kruh|secer 10|u (umaku|senfu|ulju za)|umak od|s povrc|s crnil|spinatom|\bnar(ez\w*|es\w*)?\b|\bpoli\b|\bug\b|\bgast\w*|\bgas?\b|panko|u sugu|bolonj|rosti|przen|u brasn|\bdim|bakalar|pecena|slim|mex|\bfix|za salatu s")
# a pack that names one of these is refused unless the ingredient itself is that: chicken couscous is not couscous
HIDDEN = {"meat": re.compile(r"pile[ct]|pure[ct]|june[ct]|goved|svinj|slanin|sunk|mesn|\bmes[oau]\b|bolog|patk|gusk|prsut|telec|telet"),
          "fish": re.compile(r"tunj?[aeou]m?\b|losos|srdel|inc?un|oslic|skamp|kozic|lignj|plodov\w+ mor|\brib"),
          "dairy": re.compile(r"\bsir\w{0,3}\b|mozzar|ricot|parmez|gorgonz|vrhnj|jogurt|mlijek|mlijec|maslac|carbonar|pesto"),
          "gluten": re.compile(r"kruh|tjest|pohan|panir|pecivo|lepinj|\bkeks"),
          "egg": re.compile(r"\bjaj")}
KINDS = {"protein": 70, "starch": 60, "vegetable": 100}  # least grams for one person, as bought
AS_BOUGHT = {"potatoes": 200, "bread": 60, "gnocchi": 150, "lentils": 60, "beans": 60, "chickpeas": 60, "chicken legs": 150}
MOST = 700  # grams of food for one person; more is waste
DIETS = {"anything": set(), "vegetarian": {"meat", "fish"}, "vegan": {"meat", "fish", "dairy", "egg"}, "no milk": {"dairy"}, "no gluten": {"gluten"}, "no eggs": {"egg"}, "no fish": {"fish"}}


def fold(s):
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d").replace("dj", "d"))
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip()


def shelf_name(name):
    """Drop shop brands in front: 'KLC.Mrkva', 'K-Bio.Crvena leća'."""
    return re.sub(r"^(klc|kpur|kveg|k-bio|k-plus|k plus|cekin|ledo|bio|eko|frozy|vindija)[ .]+", "", fold(name))


def ingredient(name):
    s = shelf_name(name)
    if NOT.search(s):
        return None
    n = next((n for n, f in F.items() if f["look"].match(s)), None)
    return None if n and any(tag not in F[n]["tags"] and p.search(s) for tag, p in HIDDEN.items()) else n


def sold(name, unit, quantity, food):
    """How it is sold: (grams, loose, price factor), or None when that cannot be told from the shop's list."""
    s = fold(name).replace(",", ".")
    if unit.lower() == "kg":
        about = re.search(r"\bcca\.? ?(\d+(?:\.\d+)?) ?(kg|gr|g)\b", s)
        if about:  # a piece of about 800 g with a price per kilo; big blocks are cut at the counter
            g = float(about[1]) * (1000 if about[2] == "kg" else 1)
            return (g, False, g / 1000) if g < 2000 else (1000, True, 1)
        # "500 g" and a price for a kilo: nobody can tell whether the price is for the pack
        return None if re.search(r"\d ?(kg|gr|g)\b", s) else (1000, True, 1)
    g = grams(name, unit, quantity, food)
    return (g, False, 1) if g else None


def grams(name, unit, quantity, food):
    """Weight of one pack; 0 when it cannot be read."""
    s = fold(name).replace(",", ".")
    if F[food]["piece"]:
        m = re.search(r"\b(\d+) ?(/1|kom)", s)
        return F[food]["piece"] * int(m[1]) if m else F[food]["piece"] if unit.lower() != "kg" else 1000
    if unit.lower() == "kg":
        return 1000
    drained = re.search(r"\d+ ?(?:g|ml)? ?/ ?(\d{2,4}) ?g\b", s)  # "400 g/260 g": the second is without the water
    if drained:
        return float(drained[1])
    m = re.search(r"(?:(\d+) ?x ?)?(\d+(?:\.\d+)?) ?(kg|gr|g|ml|l)\b", s)
    if m:
        return int(m[1] or 1) * float(m[2]) * (1000 if m[3] in ("kg", "l") else 1)
    q = re.match(r"([\d.]+) ?(kg|l)?", quantity.lower().replace(",", "."))
    return float(q[1]) * 1000 if q and 0 < float(q[1]) < 6 and (q[2] or float(q[1]) != 1) else 0
