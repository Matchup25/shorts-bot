"""Cartoon style (Dec 29 2026): the only style of the channel's Shorts. Round characters with thick outlines, coloured places,
a cut about every 2-3 seconds, words that pop, a counter in the corner.

The AI is only the director: for every shot it chooses a place, who is there, what they do, wear and feel, and which things
appear, all from the library in video/src/cartoon (123 costumes, 65 places, 900+ things...). Fixed code draws and places
everything, so nothing can overlap or look broken. Anything unknown is replaced by the closest thing we have, and when the
AI is not available a simple version is made without it: the bot never goes back to stock clips.
"""
import json
import re

from . import assemble
from .drawn import _cover_lines, check_cover
from .util import ROOT, log

CATALOG = json.loads((ROOT / "video" / "src" / "cartoon" / "catalog.json").read_text())
LIBRARY = ROOT / "video" / "node_modules" / "@iconify-json" / "fluent-emoji-flat" / "icons.json"
SKIP = re.compile(r"(-(dark|light|medium|medium-dark|medium-light)$)|-button|button$|-sign$|arrow|flag|keycap|zodiac|hand|finger|"
                  r"^prohibited|^no-|cigarette|pistol|syringe|kiss|couple|bikini|underwear|clock-|-thirty|o-?clock$|square|circle|-mark|"
                  r"triangle|moon-face|input|symbol|-heart$|-suit$|hotel$|^(aries|taurus|gemini|cancer|leo|virgo|libra|scorpio|"
                  r"sagittarius|capricorn|aquarius|pisces|ophiuchus|copyright|registered|multiply|minus|plus|divide|briefs|"
                  r"biting-lip|exploding-head|star-struck|head-shaking-.*|index-pointing-.*|non-potable-water|om|wheel-of-dharma)$")
PEOPLE = re.compile(r"(^|-)(person|man|woman|men|women|boy|girl|baby|people|family|face|child|adult|prince|princess|santa|mrs|mx|"
                    r"merperson|mermaid|merman|elf|genie|fairy|vampire|zombie|mage|superhero|supervillain|ninja|guard|detective|police|judge|"
                    r"farmer|cook|student|teacher|pilot|astronaut|firefighter|singer|artist|scientist|technologist|mechanic|troll|bride|"
                    r"speaking|bust|busts|breast|pregnant|deaf|health|office|factory-worker|construction-worker|older|beard|skier|snowboarder|"
                    r"selfie|horse-racing)(-|$)")
ALIAS = {"car": "automobile", "plane": "airplane", "football": "soccer-ball", "soccer": "soccer-ball", "ball": "soccer-ball", "money": "money-bag",
         "cash": "money-with-wings", "earth": "globe-showing-europe-africa", "globe": "globe-showing-europe-africa", "world": "globe-showing-americas",
         "clock": "alarm-clock", "time": "hourglass-not-done", "tree": "deciduous-tree", "phone": "mobile-phone", "computer": "laptop", "letter": "envelope",
         "mail": "envelope", "paper": "page-facing-up", "contract": "scroll", "document": "page-facing-up", "book": "closed-book", 
         "gold": "coin", "coins": "coin", "medal": "military-medal", "food": "pot-of-food", "meat": "cut-of-meat", "beer": "beer-mug", "wine": "wine-glass",
         "coffee": "hot-beverage", "tea": "teacup-without-handle", "sunshine": "sun", "lightning": "high-voltage", "poison": "skull-and-crossbones",
         "poop": "pile-of-poo", "gift": "wrapped-gift", "box": "package", "suitcase": "luggage", "bag": "backpack", "map": "world-map", "wood-log": "wood",
         "diamond": "gem-stone", "ring-diamond": "ring", "germ": "microbe", "virus": "microbe", "bacteria": "microbe", "ice-cube": "ice", "wave": "water-wave",
         "boat": "sailboat", "warship": "ship", "cannon": "bomb", "explosion": "collision", "fight": "collision", "idea": "light-bulb", "bulb": "light-bulb",
         "train": "locomotive", "bone-skeleton": "bone", "dinosaur": "t-rex", "stone": "rock", "meteor": "comet", "asteroid": "comet", "mask": "performing-arts",
         "horseshoe": "horse", "pigeon": "dove", "seagull": "bird", "wheat": "sheaf-of-rice", "corn": "ear-of-corn", "steak": "cut-of-meat"}
# every scene gets one special shot, so that no two videos and no two scenes look the same
MUST = ["one spectacular \"scene\" with \"words\", then a \"close\"", "one shot must be \"compare\"", "one shot must be \"board\" or \"map\"", "one shot must be \"burst\"",
        "one shot must be \"stack\" or \"compare\"", "one shot must be \"burst\" or \"number\"", "one shot must be \"compare\" or \"board\"", "ends with a \"close\" or a silly \"scene\""]
SUITED = {"space", "orbit", "moon", "mars"}
KINDS = ["scene", "close", "burst", "compare", "crowd", "stack", "board", "number", "chart", "map"]
MOTIONS = ["pop", "slam", "left", "right", "cross", "float", "spin", "shake", "grow", "shrink", "bounce", "rise", "flyaway", "pulse", "swing"]
COLORS = ["orange", "blue", "purple", "red", "green", "yellow", "pink", "navy", "teal", "dark"]
EFFECTS = ["", "confetti", "laugh", "poof", "question"]
CAMERAS = ["", "zoomout", "zoomin", "close", "shake"]
MALE_HAIR, FEMALE_HAIR = {"long": "short", "bob": "short", "bun": "short", "pigtails": "short"}, {"balding": "bun", "bald": "bob"}
PAST = {"king", "queen", "prince", "princess", "knight", "peasant", "nobleman", "lady", "servant", "jester", "viking", "pirate", "samurai", "ninja", "kimono", "roman",
        "legionary", "greek", "gladiator", "egyptian", "pharaoh", "caveman", "aztec", "inuit", "victorian", "victorianlady", "colonial", "napoleon", "cowboy", "monk"}
STYLE_TAG = "cartoon-v1"
CREDIT = "Animation: World in a Shot. Some objects: Microsoft Fluent Emoji (MIT). Maps: Natural Earth."
COUNTRIES_OK = re.compile(r"^[A-Za-z .'()-]{3,40}$")


def things() -> dict:
    icons = json.loads(LIBRARY.read_text())["icons"]
    out = {k: v["body"] for k, v in icons.items() if not SKIP.search(k) and not PEOPLE.search(k)}
    out.update({k: "" for k in CATALOG["own"]})     # our own drawings (video/src/cartoon/own.ts)
    return out


def _key(x) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(x or "").lower()).strip("-")


UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
                                    "nineteen".split())}
TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
BIG = {"hundred": 100, "thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}


def said_numbers(text: str) -> set:
    """Every number in a text, written in digits or in words ("more than eight thousand" -> 8000)."""
    out, total, cur, on = set(), 0.0, 0.0, False
    for w in re.findall(r"\d[\d,]*(?:\.\d+)?|[a-z]+|[.,;:!?]", text.lower().replace("-", " ")) + ["."]:
        if w[0].isdigit():
            if on:
                out.add(total + cur)
            total, cur, on = 0.0, float(w.replace(",", "").rstrip(".")), True
            out.add(cur)
        elif w in UNITS or w in TENS:
            v = UNITS.get(w, TENS.get(w))
            out.add(float(v))
            cur, on = cur + v, True
        elif w in BIG and on:
            if BIG[w] == 100:
                cur = max(cur, 1) * 100
            else:
                total, cur = total + max(cur, 1) * BIG[w], 0.0
        elif w in ("and", "a", "an") and on:
            continue
        elif on:
            out.add(total + cur)
            total, cur, on = 0.0, 0.0, False
        if w in ("hundred", "thousand", "million") and not on:
            out.add(BIG[w])
    for a, b in (("half", 50), ("half", 0.5), ("double", 2), ("twice", 2), ("once", 1), ("dozen", 12), ("nobody", 0), ("no", 0)):
        if re.search(rf"\b{a}\b", text.lower()):
            out.add(float(b))
    return out


def honest(text: str, said: set) -> bool:
    """Numbers on the screen must be numbers the narrator says (they are the ones that passed the fact-check)."""
    return said_numbers(re.sub(r"[A-Za-z]+", " ", text)) <= said


def find_thing(name, lib: dict) -> str | None:
    k = _key(name)
    if not k:
        return None
    for c in (k, ALIAS.get(k, ""), k.rstrip("s"), ALIAS.get(k.rstrip("s"), ""), k + "s"):
        if c in lib:
            return c
    ws = set(k.split("-"))
    best = max(((len(ws & set(c.split("-"))) / len(ws | set(c.split("-"))), -len(c), c) for c in lib), default=(0, 0, ""))
    return best[2] if best[0] >= 0.5 else None


def pick(value, options, default=None):
    """The option that was meant: exact, without spaces and dashes, or sharing its beginning."""
    k = re.sub(r"[^a-z0-9]", "", str(value or "").lower())
    if not k:
        return default
    for o in options:
        if re.sub(r"[^a-z0-9]", "", o) == k:
            return o
    for o in options:
        if len(o) > 3 and (k.startswith(o) or k.endswith(o) or (len(k) > 3 and o.startswith(k))):
            return o
    return default


COSTUME_ALIAS = {"businessman": "suit", "businesswoman": "suit", "ceo": "boss", "lawyer": "suit", "engineer": "builder", "worker": "builder", "emperor": "roman",
                 "senator": "roman", "bishop": "priest", "cardinal": "pope", "guardsman": "guard", "officer": "police", "cop": "police", "slave": "servant",
                 "commoner": "peasant", "villager": "peasant", "merchant": "nobleman", "duke": "nobleman", "aristocrat": "nobleman", "kid": "tshirt", "casual": "tshirt",
                 "inventor": "victorian", "professor": "teacher", "swimmer": "swimwear", "runner": "gym", "athlete": "gym", "coach": "gym", "player": "football",
                 "hunter": "caveman", "cook": "chef", "actor": "tuxedo", "president": "suit", "journalist": "newsanchor", "hacker": "hoodie", "programmer": "hoodie"}


def _costume(value, default="tshirt"):
    k = re.sub(r"[^a-z]", "", str(value or "").lower())
    return pick(value, CATALOG["costumes"]) or COSTUME_ALIAS.get(k) or default


def _text(value, limit) -> str:
    """Words on screen: short, whole words, only characters our lettering has."""
    s = re.sub(r"[^\w\s'&%$€£.,:!?+/°-]", "", str(value or "").replace("’", "'")).strip()
    s = re.sub(r"\s+", " ", s)
    while len(s) > limit and " " in s:
        s = s.rsplit(" ", 1)[0]
    return s[:limit].strip(" ,-")


def _num(value):
    try:
        return float(re.sub(r"[^0-9.\-]", "", str(value)))
    except ValueError:
        return None


# ---------------------------------------------------------------------------------------------------- the director
def _prompt(script: dict, lib: dict, feedback: str) -> str:
    lines = "\n".join(f'SCENE {i + 1} [{script.get("counter", "STEP")} {s.get("counter", "")}, hero is: {s.get("role") or "-"}; {MUST[i % len(MUST)]}]: "{s["narration"]}"'
                      for i, s in enumerate(script["scenes"]))
    c = CATALOG
    return f"""You are the director of a funny animated Short: round cartoon characters, bright places, a cut every 2-3 seconds. You decide what
the viewer SEES while the narrator speaks. With the sound off the story must still be clear and make people smile.

VIDEO: {script['title']}
{lines}

1. "cast": 1-5 characters who appear in the video. The first is the hero, present in most scenes and recognisable everywhere by the
   same face and hair (only costume and age change as the story goes on). For each: "id" (one word), "sex" m or f, "age" one of
   baby child teen adult old, "skin", "hair", "haircolor", "beard", "glasses" ("" round square monocle eyepatch), "build" (normal thin big
   strong), "costume", "hat" ("" = the usual hat of that costume, "none" = no hat).
   Historical people: true sex, age, plausible skin and hair for the place and time, clothes of the period. "You" stories: any hero.
2. For every scene 2-4 SHOTS (a shot lasts 1.5-3.5 seconds, about 4-9 words). Each has "from": the first 2-4 words, copied from the narration,
   where the shot begins (the first shot of a scene begins with the scene's first words). Cut on the joke: the short dry aside at the end of a
   scene is ALWAYS its own shot, usually a "close" on a face.

KINDS OF SHOT ("kind")
- "scene": a place with people and things. The normal one.
- "close": the face of one person fills the screen, with an emotion; optional "things" fly around the head.
- "burst": one thing (or up to 3) huge in front of light rays.
- "compare": "left" and "right", each {{"person": {{...}} or null, "thing": "...", "label": "...", "color": "..."}}: two options, before/after, dream/reality.
- "crowd": many people and a big counter: "from_n", "to_n", "unit" ("APPLICANTS"), "unit2" (what is left, "SELECTED"), "extrasCostume" (what they wear). For big numbers of people.
- "stack": the first person holds up "labels" that fall on their arms one by one, the last is the heaviest.
- "board": a list of up to 5 "labels" on a blackboard (or "style": "paper"), with "title"; marks check, x or "".
- "number": a big number counts up: "to_n", "unit", "prefix" ("$"), "suffix" ("%"), one of "things".
- "chart": "bars": [{{"label", "value", "show", "thing"}}] 2-4 bars, only with numbers from the narration.
- "map": "map": {{"country", "label", "lat", "lon"}}: where on Earth. At most once.
Use at least 4 different kinds in the video, and "scene" for about half of the shots.

IN A SHOT
- "place": one of the places. "time": day, night, sunset. "weather": "", rain, storm, snow.
- "people": up to 3: {{"id", "at": left center right, "pose", "face", "costume", "age", "hat", "item", "say", "enter"}}. Give costume, age and hat only when
  they differ from the cast. "item": a thing held in the hand. "say": speech bubble, max 4 words, only sometimes. "enter": "", left, right, drop, pop, run.
- "extras": 0-6 people in the background, "extrasCostume" when they share one (soldiers, students) and ALWAYS in
  stories of the past, "extrasPose".
- "things": up to 3: {{"name", "at": left center right, "level": ground air rain, "size": S M L XL, "motion", "count": 1-6, "label", "cue"}}. "rain" = many falling from
  the sky. "label": a small sign on it, max 2 words, "" normally. "cue": the word of the narration at which it appears.
- "words": {{"value", "style": title sign stamp, "color": yellow red green blue white dark}}: max 3 words on a big sign: a verdict, a price, a rule ("DENIED",
  "12 YEARS"). In about one shot out of three. Never repeat what the caption already says word for word.
- "camera": "", zoomout (reveal), zoomin (tension), close, shake (impact). "effect": "", confetti, laugh, poof (with "effectText"), question.
- "role": only when the hero's role changes in this shot.

GOOD DIRECTING
- Show exactly what the sentence says, then add one visual joke of your own (a label, a prop, a face, somebody in the background).
- Faces carry the comedy: exaggerate, and change the face at every cut. Contrast: a calm face in chaos, panic in a calm place.
- Never two shots in a row with the same place, pose AND face. Change size and kind all the time.
- The first shot is the most spectacular image of the whole story, with the hero already at the goal and one big sign in "words".
- The last shot is the punchline: one clear, silly image that holds.
- Truth: every number on the screen (signs, counters, charts) must be a number the narrator says. Objects, clothes and buildings of the right period and country (no phones in 1800, no castle in ancient Egypt). Never a
  drawing that says something false. No blood, no weapon pointed at someone, no corpse: a poof, a tombstone, a ghost or an empty chair instead.

NAMES YOU MAY USE (only these, spelled exactly)
costumes: {", ".join(c["costumes"])}
hats: {", ".join(c["hats"])}
hair: {", ".join(c["hairs"])}   haircolor: {", ".join(c["haircolors"])}   beard: {", ".join(c["beards"])}   skin: {", ".join(c["skins"])}
poses: {", ".join(c["poses"])}
faces: {", ".join(c["faces"])}
places: {", ".join(c["places"])}
motions: {", ".join(MOTIONS)}
colors: {", ".join(COLORS)}
things (also for "item"): {", ".join(sorted(lib))}

3. "music": the ONE track that fits this story and its humour (light and playful unless the story is grave). Exact file name:
{assemble.track_list()}
   Not these, just used: {", ".join(script.get("avoid_music") or []) or "-"}
4. "cover": the picture people see before they tap, small like a stamp: "text" 2-5 words, max 24 letters, not the title again, true, impossible to
   ignore; "hot": its strongest word; "person": {{"id", "face", "costume", "pose"}}; "thing": one thing; "color": one of the colors{", not " + ", ".join(script["avoid_colors"]) if script.get("avoid_colors") else ""}.
{feedback}
Return JSON: {{"cast": [...], "music": "file.mp3", "cover": {{...}}, "scenes": [{{"shots": [{{"from": "...", "kind": "scene", "place": "...", "people": [...],
"things": [...], "words": null, "camera": "", "effect": ""}}]}}]}} with exactly {len(script['scenes'])} scenes, in order. Leave out fields you do not need."""


def _norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def _word_index(phrase, words: list, start: int = 0) -> int | None:
    """Where a phrase begins in the narration (its first words are enough)."""
    p = [_norm(w) for w in str(phrase or "").split() if _norm(w)]
    for n in (min(3, len(p)), min(2, len(p)), 1):
        if n < 1 or (n == 1 and len(p) > 1 and len(p[0]) < 4):
            continue
        for i in range(start, len(words) - n + 1):
            if words[i:i + n] == p[:n]:
                return i
    return None


def _person(p, cast: dict, lib: dict, i: int = 0) -> dict | None:
    if isinstance(p, str):
        p = {"id": p}
    if not isinstance(p, dict):
        return None
    pid = _key(p.get("id"))
    if pid not in cast:
        pid = next((c for c in cast if pid and (pid in c or c in pid)), None if pid and i else next(iter(cast)))
        if not pid:
            return None
    out = {"id": pid, "pose": pick(p.get("pose"), CATALOG["poses"], "stand"), "face": pick(p.get("face"), CATALOG["faces"], "smile")}
    if p.get("at") in ("left", "center", "right"):
        out["at"] = p["at"]
    if p.get("costume"):
        out["costume"] = _costume(p["costume"], cast[pid]["costume"])
    if p.get("age") in ("baby", "child", "teen", "adult", "old"):
        out["age"] = p["age"]
    if p.get("hat"):
        out["hat"] = "none" if _key(p["hat"]) == "none" else pick(p["hat"], CATALOG["hats"], None) or ""
    item = find_thing(p.get("item"), lib)
    if item:
        out["item"] = item
        if out["pose"] in ("stand", "wave", "smile", "hips"):
            out["pose"] = "hold"
    say = _text(p.get("say"), 24)
    if say:
        out["say"] = say
    if p.get("enter") in ("left", "right", "drop", "pop", "run"):
        out["enter"] = p["enter"]
    if p.get("size") in ("S", "M", "L"):
        out["size"] = p["size"]
    return out


def _cast(raw, script: dict) -> dict:
    cast = {}
    for c in (raw if isinstance(raw, list) else [])[:6]:
        if not isinstance(c, dict):
            continue
        cid = _key(c.get("id")) or f"p{len(cast)}"
        sex = "f" if str(c.get("sex", "")).lower().startswith(("f", "w")) else "m"
        hair = pick(c.get("hair"), CATALOG["hairs"], "long" if sex == "f" else "short")
        hair = (FEMALE_HAIR if sex == "f" else MALE_HAIR).get(hair, hair)
        cast[cid] = {"id": cid, "sex": sex, "age": c.get("age") if c.get("age") in ("baby", "child", "teen", "adult", "old") else "adult",
                     "skin": pick(c.get("skin"), CATALOG["skins"], "light"), "hair": hair,
                     "haircolor": pick(c.get("haircolor"), CATALOG["haircolors"], "brown"),
                     "beard": "none" if sex == "f" else pick(c.get("beard"), CATALOG["beards"], "none"),
                     "glasses": c.get("glasses") if c.get("glasses") in ("round", "square", "monocle", "eyepatch") else "",
                     "build": c.get("build") if c.get("build") in ("thin", "big", "strong") else "normal",
                     "costume": _costume(c.get("costume")), "hat": "none" if _key(c.get("hat")) == "none" else pick(c.get("hat"), CATALOG["hats"], "") or ""}
    if not cast:   # the channel's own hero
        cast["hero"] = {"id": "hero", "sex": "m", "age": "adult", "skin": "light", "hair": "curly", "haircolor": "navy", "beard": "none", "glasses": "",
                        "build": "normal", "costume": "tshirt", "hat": ""}
    return cast


def _things(raw, lib: dict, missing: list) -> list:
    out = []
    for q in (raw if isinstance(raw, list) else [])[:4]:
        q = {"name": q} if isinstance(q, str) else q
        if not isinstance(q, dict):
            continue
        name = find_thing(q.get("name"), lib)
        if not name:
            missing.append(str(q.get("name"))[:30])
            continue
        n = _num(q.get("count"))
        t = {"name": name, "at": q.get("at") if q.get("at") in ("left", "center", "right") else "right",
             "level": q.get("level") if q.get("level") in ("ground", "air", "rain") else "ground",
             "size": q.get("size") if q.get("size") in ("S", "M", "L", "XL") else "M", "count": int(min(6, max(1, n or 1))),
             "label": _text(q.get("label"), 16), "cue": str(q.get("cue") or "")}
        m = pick(q.get("motion"), MOTIONS)
        if m:
            t["motion"] = m
        out.append(t)
    return out[:3]


def _labels(raw, limit: int) -> list:
    out = []
    for q in (raw if isinstance(raw, list) else [])[:limit]:
        q = q if isinstance(q, dict) else {"text": q}
        t = _text(q.get("text") or q.get("label") or q.get("value"), 26)
        if t:
            out.append({"text": t, "mark": q.get("mark") if q.get("mark") in ("check", "x") else "", "cue": str(q.get("cue") or t)})
    return out


def _shot(raw: dict, cast: dict, lib: dict, missing: list, prev_place: str, said: set | None = None) -> dict:
    kind = pick(raw.get("kind"), KINDS, "scene")
    people = [p for p in (_person(p, cast, lib, i) for i, p in enumerate((raw.get("people") or [])[:4])) if p][:3]
    seen, uniq = set(), []
    for p in people:
        if p["id"] not in seen:
            seen.add(p["id"])
            uniq.append(p)
    s = {"kind": kind, "place": pick(raw.get("place"), CATALOG["places"], prev_place), "people": uniq, "things": _things(raw.get("things"), lib, missing)}
    if raw.get("time") in ("night", "sunset"):
        s["time"] = raw["time"]
    if raw.get("weather") in ("rain", "storm", "snow"):
        s["weather"] = raw["weather"]
    for k, options in (("camera", CAMERAS), ("effect", EFFECTS), ("color", COLORS)):
        v = pick(raw.get(k), [o for o in options if o])
        if v:
            s[k] = v
    if s.get("effect") == "poof":
        s["effectText"] = _text(raw.get("effectText"), 12) or "POOF!"
    n = _num(raw.get("extras"))
    if n:
        s["extras"] = int(min(6, max(0, n)))
        if raw.get("extrasPose"):
            s["extrasPose"] = pick(raw["extrasPose"], CATALOG["poses"], "stand")
    hero_wears = next(iter(cast.values()))["costume"]
    if raw.get("extrasCostume"):
        s["extrasCostume"] = _costume(raw["extrasCostume"], hero_wears)
    elif (s.get("extras") or kind == "crowd") and hero_wears in PAST:   # nobody in a T-shirt in ancient Rome
        s["extrasCostume"] = hero_wears
    w = raw.get("words")
    w = {"value": w} if isinstance(w, str) else w
    if isinstance(w, dict) and _text(w.get("value"), 26) and (said is None or honest(_text(w.get("value"), 26), said)):
        s["words"] = {"value": _text(w.get("value"), 26), "style": w.get("style") if w.get("style") in ("stamp", "sign") else "title",
                      "color": w.get("color") if w.get("color") in ("yellow", "red", "green", "blue", "white", "dark") else "yellow", "cue": str(w.get("cue") or "")}
    if s.get("words"):
        for t in s["things"]:
            if t["level"] == "air":
                t["label"] = ""      # it would sit under the big sign
    if raw.get("role"):
        s["role"] = _text(raw["role"], 16)
    # the special kinds need their data; without it the shot becomes a normal one
    if kind in ("number", "crowd"):
        a, b = _num(raw.get("from_n")), _num(raw.get("to_n") or raw.get("to") or raw.get("value"))
        if b is None or abs(b) > 1e13 or (said is not None and (b not in said or (a or 0) not in said | {0.0})):
            log(f"    (a number nobody says was left out: {b})")
            s["kind"] = "scene"
        else:
            s.update({"from": a or 0, "to": int(b) if b == int(b) else round(b, 1), "unit": _text(raw.get("unit"), 20), "unit2": _text(raw.get("unit2"), 20),
                      "prefix": _text(raw.get("prefix"), 2), "suffix": _text(raw.get("suffix"), 3)})
            if kind == "number" and b >= 1e6:
                for size, name in ((1e12, "TRILLION"), (1e9, "BILLION"), (1e6, "MILLION")):
                    if b >= size:
                        v = round(b / size, 1)
                        s.update({"to": int(v) if v == int(v) else v, "unit": f"{name} {s['unit']}".strip()})
                        break
    elif kind in ("stack", "board"):
        s["labels"] = [x for x in _labels(raw.get("labels"), 4 if kind == "stack" else 5) if said is None or honest(x["text"], said)]
        s["title"] = _text(raw.get("title"), 22)
        if raw.get("style") == "paper":
            s["style"] = "paper"
        if not s["labels"] or (kind == "stack" and not uniq):
            s["kind"] = "scene"
    elif kind == "compare":
        for side in ("left", "right"):
            q = raw.get(side) if isinstance(raw.get(side), dict) else {}
            p = _person(q["person"], cast, lib) if q.get("person") else None
            t = find_thing(q.get("thing"), lib)
            s[side] = {"label": _text(q.get("label"), 18), "color": pick(q.get("color"), COLORS, "teal" if side == "left" else "orange"),
                       **({"person": p} if p else {}), **({"thing": t} if t else {})}
        if not all(s[x].get("person") or s[x].get("thing") for x in ("left", "right")):
            s["kind"] = "scene"
    elif kind == "chart":
        bars = [{"label": _text(q.get("label"), 14), "value": _num(q.get("value")), "show": _text(q.get("show"), 12) or _text(q.get("value"), 12),
                 "thing": find_thing(q.get("thing"), lib)} for q in (raw.get("bars") or [])[:4]
                if isinstance(q, dict) and _num(q.get("value")) is not None and (said is None or _num(q["value"]) in said)]
        s["bars"] = bars
        if len(bars) < 2:
            s["kind"] = "scene"
    elif kind == "map":
        m = raw.get("map") if isinstance(raw.get("map"), dict) else {}
        lat, lon = _num(m.get("lat")), _num(m.get("lon"))
        if not COUNTRIES_OK.match(str(m.get("country") or "")) or lat is None or lon is None or abs(lat) > 85 or abs(lon) > 180:
            s["kind"] = "scene"
        else:
            s["map"] = {"country": str(m["country"]), "label": _text(m.get("label") or m["country"], 20), "lat": lat, "lon": lon}
    if s["kind"] == "burst":
        for t in s["things"]:
            t["count"] = min(t["count"], 3) if len(s["things"]) == 1 else 1
            if t.get("motion") in ("flyaway", "shrink", "cross"):
                t["motion"] = "slam"          # alone on the screen it must stay
    if s["kind"] == "burst" and not s["things"]:
        s["kind"] = "close" if uniq else "scene"
    if s["kind"] == "close":
        s["people"] = uniq[:1] or [{"id": next(iter(cast)), "pose": "stand", "face": "shock"}]
        s.pop("camera", None)
        if s["people"][0]["pose"] in ("lie", "fall", "swim", "jump", "float", "run", "walk", "sneak", "push", "pull", "sit"):
            s["people"][0]["pose"] = "stand"
    if s["kind"] == "scene" and not s["people"] and s["things"] and not s.get("extras") and all(t["level"] != "rain" for t in s["things"]):
        s["kind"] = "burst"        # a lonely thing in an empty room looks like a mistake
    if s["kind"] == "scene" and not s["people"] and not s["things"]:
        s["people"] = [{"id": next(iter(cast)), "pose": "stand", "face": "smile"}]
    return s


def _split(shots: list, words: list, cast: dict) -> list:
    """Puts every shot at its word; a scene without cuts gets one, a cut after less than 2 words is dropped."""
    out, last = [], -9
    for i, (raw, s) in enumerate(shots):
        k = 0 if i == 0 else _word_index(raw.get("from"), words, max(0, last + 1))
        if k is None:
            k = round(len(words) * i / len(shots))
        if i and (k <= last + 1 or k >= len(words)):
            continue
        s["w"] = last = k
        out.append(s)
    longest = max(((b - a["w"], j) for j, (a, b) in enumerate(zip(out, [x["w"] for x in out[1:]] + [len(words)]))), default=(0, 0))
    if longest[0] > 12 and len(out) < 4:      # more than about 4.5 seconds without a cut: a close-up of who is there
        j = longest[1]
        s = out[j]
        who = (s.get("people") or [{"id": next(iter(cast)), "pose": "stand", "face": "think"}])[0]
        mid = s["w"] + longest[0] // 2
        extra = ({"kind": "close", "place": s["place"], "people": [{**who, "say": "", "enter": ""}], "things": s.get("things", [])[:2], "w": mid} if s["kind"] != "close"
                 else {"kind": "scene", "place": s["place"], "people": [who], "things": s.get("things", [])[:2], "w": mid})
        out.insert(j + 1, extra)
    return out


LIVELY = {"shock": "panic", "scared": "cower", "happy": "cheer", "laugh": "clap", "smug": "hips", "proud": "hips", "think": "think", "talk": "point", "shout": "pointup",
          "flat": "shrug", "bored": "hips", "dizzy": "panic", "pain": "panic", "love": "hug", "evil": "clap", "smile": "wave", "crazy": "dance", "cry": "facepalm", "sad": "facepalm"}
CROWDED = {"street", "city", "market", "castlehall", "school", "office", "restaurant", "stadium", "airport", "trainstation", "rome", "colosseum", "medieval", "village",
           "throneroom", "church", "museum", "shop", "beach", "park", "factory", "gym", "battlefield", "ship", "courtroom", "greece", "egypt"}


def _enliven(scenes: list, cast: dict) -> None:
    """Nobody just stands there, and busy places are not empty (the light AI model forgets both)."""
    hero_wears = next(iter(cast.values()))["costume"]
    for n, s in enumerate(s for x in scenes for s in x):
        if s["kind"] != "scene":
            continue
        for p in s["people"]:
            if p["pose"] == "stand":
                p["pose"] = LIVELY.get(p["face"], "stand")
        if len(s["people"]) == 1 and not s["things"] and not s.get("extras") and s["place"] in CROWDED and n % 2 == 0:
            s["extras"] = 3 + n % 3
            if hero_wears in PAST and not s.get("extrasCostume"):
                s["extrasCostume"] = "peasant" if hero_wears in ("servant", "king", "queen", "knight", "nobleman", "lady", "prince", "princess", "monk") else hero_wears


def _dress(shots: list, cast: dict) -> list:
    """Within a scene everybody keeps the clothes they were given, also in the close-ups; in space they wear a space suit."""
    wears, place = {}, None
    for s in shots:
        if s["kind"] in ("scene", "stack"):
            if s["place"] != place:
                place = s["place"]
        for p in s["people"]:
            free = p.get("costume") or cast[p["id"]]["costume"]
            if place in SUITED and free not in ("robot", "ghost", "angel", "superhero", "flightsuit"):
                p["costume"] = "astronaut"
            elif p.get("costume"):
                wears[p["id"]] = p["costume"]
            elif p["id"] in wears:
                p["costume"] = wears[p["id"]]
    return shots


def _parse(data: dict, script: dict, lib: dict) -> tuple:
    cast, missing, scenes, problems = _cast(data.get("cast"), script), [], [], []
    said = said_numbers(" . ".join([script["title"]] + [s["narration"] for s in script["scenes"]]))
    place = "street"
    raws = [s for s in data.get("scenes", []) if isinstance(s, dict)]
    if len(raws) != len(script["scenes"]):
        problems.append(f"You returned {len(raws)} scenes instead of {len(script['scenes'])}.")
    for i, sc in enumerate(script["scenes"]):
        words = [_norm(w) for w in sc["narration"].split()]
        raw = raws[i] if i < len(raws) else {}
        shots = []
        for r in (raw.get("shots") or [])[:5]:
            if isinstance(r, dict):
                s = _shot(r, cast, lib, missing, place, said)
                place = s["place"]
                shots.append((r, s))
        if not shots:
            shots = [({}, s) for s in simple_scene(sc, cast, lib, place, i)]
            problems.append(f"Scene {i + 1} had no shots.")
        scenes.append(_dress(_split(shots, words, cast), cast))
    _enliven(scenes, cast)
    flat = [s for x in scenes for s in x]
    if len({s["kind"] for s in flat}) < 3:
        problems.append("Almost every shot is of the same kind: use at least 4 kinds.")
    same = sum(1 for a, b in zip(flat, flat[1:]) if (a["kind"], a["place"], [(p["id"], p["pose"], p["face"]) for p in a["people"]], [t["name"] for t in a["things"]])
               == (b["kind"], b["place"], [(p["id"], p["pose"], p["face"]) for p in b["people"]], [t["name"] for t in b["things"]]))
    if same:
        problems.append(f"{same} shots are identical to the one before: change pose, face, place or kind.")
    if len(flat) < 2 * len(scenes) - 2:
        problems.append(f"Only {len(flat)} shots: give 2-4 per scene.")
    alone = sum(1 for s in flat if len(s["people"]) == 1 and s["kind"] == "scene" and not s.get("extras"))
    if len(cast) < 2 or alone > 0.75 * max(1, sum(1 for s in flat if s["kind"] == "scene")):
        problems.append("The hero is almost always alone: put other characters in the cast (2-4) and in the shots; they react, laugh, give orders.")
    if missing:
        problems.append(f"These things are not in the library, use other names: {sorted(set(missing))}.")
    return cast, scenes, problems, missing


PLACE_WORDS = {"space": "space", "moon": "moon", "king": "throneroom", "queen": "throneroom", "castle": "castle", "school": "school", "study": "library", "book": "library",
               "hospital": "hospital", "doctor": "hospital", "court": "courtroom", "prison": "prison", "jail": "prison", "sea": "ship", "ship": "ship", "sail": "ship", "ocean": "underwater",
               "water": "beach", "dive": "underwater", "rome": "rome", "roman": "rome", "egypt": "egypt", "pharaoh": "egypt", "farm": "farm", "forest": "forest", "snow": "snow", "ice": "arctic",
               "city": "city", "office": "office", "job": "office", "bank": "bank", "money": "bank", "church": "church", "pope": "church", "stadium": "stadium", "match": "stadium",
               "plane": "airplane", "airport": "airport", "train": "trainstation", "factory": "factory", "cook": "kitchen", "eat": "restaurant", "sleep": "bedroom", "bed": "bedroom",
               "war": "battlefield", "army": "battlefield", "lab": "lab", "scientist": "lab", "home": "livingroom", "market": "market", "desert": "desert", "island": "beach"}


def simple_scene(sc: dict, cast: dict, lib: dict, place: str, i: int) -> list:
    """Two shots without any AI: the hero in a place the words suggest, and the first thing they name."""
    words = [_norm(w) for w in sc["narration"].split()]
    place = next((PLACE_WORDS[w] for w in words if w in PLACE_WORDS), place)
    named = [t for t in (t for t in (find_thing(w, lib) if len(w) > 3 and (w in lib or w.rstrip("s") in lib or w in ALIAS) else None for w in words) if t)]
    named = list(dict.fromkeys(named))[:3]
    hero, poses, faces = next(iter(cast)), ["point", "shrug", "cheer", "think", "walk", "panic", "show", "hips"], ["smile", "shock", "happy", "think", "smug", "scared", "talk", "flat"]
    t = [{"name": n, "at": "right", "level": "ground", "size": "L", "count": 1, "label": "", "cue": n} for n in named]
    a = {"kind": "scene", "place": place, "people": [{"id": hero, "pose": poses[i % 8], "face": faces[i % 8], "at": "left"}], "things": t[:1]}
    if i == 0:
        a["words"] = {"value": _text(sc.get("headline"), 22), "style": "title", "color": "yellow", "cue": ""}
        a["camera"] = "zoomout"
    b = ({"kind": "burst", "place": place, "people": [], "things": t[-1:]} if len(t) > 1 else
         {"kind": "close", "place": place, "people": [{"id": hero, "pose": "stand", "face": faces[(i + 3) % 8]}], "things": t})
    return [a, b]


def storyboard(brain, script: dict) -> dict:
    """The whole plan of the pictures. Never fails."""
    lib, feedback, best = things(), "", None
    for attempt in range(2):
        try:
            data = brain.ask_best(_prompt(script, lib, feedback), temperature=0.75)
            cast, scenes, problems, missing = _parse(data, script, lib)
        except Exception as exc:
            log(f"  director: no usable plan ({str(exc)[:160]})")
            continue
        n = sum(len(x) for x in scenes)
        log(f"  director: {n} shots, cast {', '.join(cast)}; " + (" ".join(problems)[:400] or "no problems"))
        if best is None or len(problems) < best[0]:
            best = (len(problems), cast, scenes, data)
        if len(problems) <= 1 and "scenes instead" not in " ".join(problems):      # one small flaw is not worth a second long answer
            break
        feedback = "YOUR LAST PLAN HAD PROBLEMS, make a better one:\n- " + "\n- ".join(problems) + "\n"
    if best:
        _, cast, scenes, data = best
    else:
        log("  director not available: simple pictures without AI")
        cast, data = _cast(None, script), {}
        place, scenes = "street", []
        for i, sc in enumerate(script["scenes"]):
            shots = simple_scene(sc, cast, lib, place, i)
            place = shots[0]["place"]
            scenes.append(_split([({}, s) for s in shots], [_norm(w) for w in sc["narration"].split()], cast))
    script["music"] = str(data.get("music") or "").strip()
    script["cover_plan"] = data.get("cover") if isinstance(data.get("cover"), dict) else {}
    for i, shots in enumerate(scenes):
        log(f"    {i + 1}: " + " | ".join(s["kind"] + ("@" + s["place"] if s["kind"] in ("scene", "stack") else "") + ":" + "+".join(
            [f"{p['id']}/{p.get('costume', cast[p['id']]['costume'])}/{p['pose']}/{p['face']}" for p in s.get("people", [])] + [t["name"] for t in s.get("things", [])]) for s in shots))
    return {"cast": cast, "scenes": scenes}


# ---------------------------------------------------------------------------------------------------- for the animation
def _used(plan_shots: list) -> set:
    names = set()
    for s in plan_shots:
        names |= {t["name"] for t in s.get("things", [])} | {p.get("item") for p in s.get("people", [])} | {b.get("thing") for b in s.get("bars", [])}
        for side in ("left", "right"):
            q = s.get(side) if isinstance(s.get(side), dict) else {}
            names |= {q.get("thing"), (q.get("person") or {}).get("item")}
    return {n for n in names if n}


def build_props(cfg: dict, script: dict, plan: dict, timings: list, words: list, audio: str, duration: float) -> dict:
    """Shots with their real times, taken from the words as they are spoken."""
    shots, role = [], ""
    for i, (sc, scene, ws) in enumerate(zip(script["scenes"], plan["scenes"], words)):
        spoken = [_norm(w["word"]) for w in ws]
        role = sc.get("role") or role
        for j, s in enumerate(scene):
            s = json.loads(json.dumps(s))
            k = min(s.pop("w", 0), len(ws) - 1)
            start = 0.0 if not shots else max(0.0, (timings[i]["start"] - 0.1) if j == 0 else ws[k]["start"] - 0.05)
            role = s.pop("role", "") or role
            s["start"], s["_k"], s["_i"] = start, k, i
            if i or j:           # the opening is about the promise: no counter yet
                s["badge"] = {"label": script.get("counter", "STEP"), "value": sc.get("counter") or str(i + 1), "role": role}
            shots.append(s)
    for a, b in zip(shots, shots[1:] + [{"start": duration}]):
        a["end"] = b["start"]
    out = []
    for s in shots:              # nothing shorter than 0.6 s
        if out and s["end"] - s["start"] < 0.6:
            out[-1]["end"] = s["end"]
        else:
            out.append(s)
    for s in out:
        ws, k = words[s.pop("_i")], s.pop("_k")
        spoken, length = [_norm(w["word"]) for w in ws], s["end"] - s["start"]

        def cue(phrase, default):
            c = _word_index(phrase, spoken, k) if phrase else None
            at = ws[c]["start"] - s["start"] - 0.05 if c is not None else default
            return round(max(0.0, min(at, max(0.0, length - 0.7))), 3)
        for n, t in enumerate(s.get("things", [])):
            t["at0"] = cue(t.pop("cue", ""), 0.05 + 0.15 * n)
        if s["kind"] in ("burst", "number") and s.get("things"):
            s["things"][0]["at0"] = 0
        if s.get("words"):
            s["words"]["at0"] = cue(s["words"].pop("cue", ""), 0.12)
        labels = s.get("labels", [])
        at = [cue(t.pop("cue", ""), -1) for t in labels]
        if any(x <= 0 for x in at[1:]) or any(b - a < 0.25 for a, b in zip(at, at[1:])):   # not one by one: spread them out
            at = [0.2 + n * max(0.0, length - 0.95) / max(1, len(labels) - 1) for n in range(len(labels))]
        for t, x in zip(labels, at):
            t["at0"] = round(max(0.0, x), 3)
        s["start"], s["end"] = round(s["start"], 3), round(s["end"], 3)
    lib = things()
    return {"channel": cfg["channel_name"], "audio": audio, "duration": round(duration, 3), "cast": plan["cast"], "shots": out,
            "words": [{"text": w["word"], "start": round(w["start"], 3), "end": round(w["end"], 3)} for ws in words for w in ws],
            "sprites": {n: lib[n] for n in _used(out) if lib.get(n)}}


def cover(cfg: dict, script: dict, plan: dict, out_path: str, number: int, brain=None) -> dict | None:
    """A cover of its own for every video: a face, a thing and a few huge words."""
    from . import render
    try:
        c, lib = script.get("cover_plan") or {}, things()
        text = _text(c.get("text"), 26).upper()
        if text and brain:
            text = _text(check_cover(brain, script, text), 30).upper()
        if not text:
            text = _text(re.sub(r"[^\w\s'’$€£%°&?!.,:\-]", "", script["title"]), 40).upper()
        lines = _cover_lines(text)
        hot = _norm(c.get("hot") or "")
        hot_line = next((i for i, l in enumerate(lines) if hot and hot in _norm(l)), len(lines) - 1)
        p = _person(c.get("person") or {"id": next(iter(plan["cast"])), "face": "shock"}, plan["cast"], lib)
        thing = find_thing(c.get("thing"), lib) or next((t["name"] for sc in plan["scenes"] for s in sc for t in s.get("things", [])), None)
        used = script.get("avoid_colors") or []
        color = pick(c.get("color"), COLORS)
        if not color or color in used[-1:] or color == "dark":
            free = [x for x in COLORS[:9] if x not in used]
            color = free[number % len(free)]
        props = {"color": color, "lines": lines, "hot": hot_line, "person": {**plan["cast"][p["id"]], **p}, "sprites": {thing: lib[thing]} if lib.get(thing or "") else {}}
        if thing:
            props["thing"] = thing
        render.still(props, out_path, "CartoonCover", 0)
        log(f"  cover: {' / '.join(lines)} on {color}")
        return {"path": out_path, "color": color, "text": text}
    except Exception as exc:
        log(f"  cover skipped: {str(exc)[:200]}")
        return None
