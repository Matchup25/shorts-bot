"""Drawn style (Dec 22 2026): marker drawings on white paper that move, for World Explained.

The AI never draws: it only chooses, for every scene, a backdrop, a few objects from a free library (Microsoft Fluent
Emoji, MIT licence) and how they move. Fixed code turns them into marker drawings and places them, so nothing can
overlap or look broken. Maps come from Natural Earth. The result feeds the Remotion composition "IllustratedShort".
"""
import json
import re
import time

from . import assemble
from .drawn_objects import OBJECTS, UPGRADE
from .util import ROOT, log

LIBRARY = ROOT / "video" / "node_modules" / "@iconify-json" / "fluent-emoji-flat" / "icons.json"
SKIP = re.compile(r"(-(dark|light|medium|medium-dark|medium-light)$)|button|-sign$|arrow|flag|keycap|zodiac|"
                  r"^(aries|taurus|gemini|cancer|leo|virgo|libra|scorpius|sagittarius|capricorn|aquarius|pisces)$|"
                  r"index-pointing|^prohibited$|^no-|cigarette|middle-finger|pistol|syringe|kiss|heart-on|couple|bikini|underwear")
# Drawings of a head alone look odd standing on the ground: full or half figures instead.
HEADS = re.compile(r"^(person|man|woman|boy|girl|baby|older-person)(-(bald|beard|blonde-hair|curly-hair|red-hair|white-hair))?$|"
                   r"-face$|^face-|^(man|woman|person)-(wearing-turban|with-veil|with-skullcap|with-crown)$")
ALIASES = {"bug": "beetle", "insect": "beetle", "moth": "butterfly", "worm": "caterpillar", "man": "man-standing", "woman": "woman-standing", "person": "person-standing", "people": "person-standing",
           "manager": "man-office-worker", "businessman": "man-office-worker", "worker": "man-construction-worker",
           "player": "person-running", "chef": "man-cook", "car": "automobile", "plane": "airplane", "football": "soccer-ball", "soccer": "soccer-ball", "ball": "soccer-ball",
           "shirt": "t-shirt", "jersey": "t-shirt", "motorbike": "motorcycle", "boat": "sailboat", "train": "locomotive",
           "church": "church", "policeman": "police-officer", "santa": "santa-claus", "cow": "cow", "money": "money-bag",
           "earth": "globe-showing-europe-africa", "globe": "globe-showing-europe-africa", "clock": "mantelpiece-clock",
           "stopwatch": "stopwatch", "tree": "deciduous-tree", "house": "house", "factory": "factory", "king": "crown"}
MOTIONS = ["pop", "slam", "enter-left", "enter-right", "enter-top", "enter-bottom", "cross-right", "cross-left",
           "float", "sway", "shake", "pulse", "none"]
SIZES = {"S": 200, "M": 310, "L": 440, "XL": 640}
WHERE = {"left": 0, "center": 1, "right": 2}


def _p(d: str, fill: str, extra: str = "") -> str:
    return f'<path d="{d}" fill="{fill}"{extra}/>'


# Backdrops: hand-made shapes in a 1000 x 1000 square; "ground" is the line on which objects stand.
_SUN = '<circle cx="850" cy="150" r="70" fill="orange"/>'
_CLOUD = ('<path d="M80 210 C30 208 34 156 86 162 C94 114 164 112 178 154 C224 136 260 178 230 214 C210 222 120 220 80 210 Z" '
          'fill="white"/>')
BACKDROPS = {
    "none": {"ground": 900, "svg": ""},
    "hills": {"ground": 800, "svg": _SUN + _CLOUD + _p("M-90 720 C120 560 300 560 480 690 C640 560 880 570 1090 700 L1090 990 L-90 990 Z", "green")
              + _p("M-90 800 C250 770 700 830 1090 790 L1090 990 L-90 990 Z", "green")},
    "sea": {"ground": 790, "svg": _SUN + _CLOUD + _p("M-90 760 C40 734 120 784 230 760 S420 736 540 760 S740 786 850 760 S1000 738 1090 760 L1090 990 L-90 990 Z", "blue")},
    "road": {"ground": 830, "svg": _SUN + _p("M-90 700 C160 560 360 590 520 700 C700 600 900 610 1090 700 Z", "green")
             + '<rect x="-90" y="700" width="1180" height="200" fill="grey"/>'
             + '<path d="M0 860 L120 860 M220 860 L340 860 M440 860 L560 860 M660 860 L780 860 M880 860 L1000 860" stroke="white" stroke-width="12"/>'},
    "city": {"ground": 880, "svg": _CLOUD + "".join(
        f'<rect x="{x}" y="{y}" width="{w}" height="{840 - y}" fill="{c}"/>' + "".join(
            f'<rect x="{x + 24 + a * 58}" y="{y + 34 + b * 82}" width="28" height="38" fill="sky" stroke-width="5"/>'
            for a in range((w - 30) // 58) for b in range(max(1, (800 - y) // 90)))
        for x, y, w, c in [(-60, 470, 190, "purple"), (130, 340, 160, "sand"), (290, 520, 210, "pink"), (500, 400, 170, "teal"),
                           (670, 540, 180, "orange"), (850, 380, 210, "purple")])
        + '<rect x="-90" y="840" width="1180" height="120" fill="grey"/>'},
    "stadium": {"ground": 860, "svg": _p("M-90 330 C250 250 750 250 1090 330 L1090 640 L-90 640 Z", "navy")
                + '<path d="M-90 420 C250 350 750 350 1090 420 M-90 520 C250 460 750 460 1090 520" />'
                + '<rect x="-90" y="620" width="1180" height="370" fill="green"/><path d="M-90 700 L1090 700" stroke="white" stroke-width="12"/>'
                + '<path d="M360 620 L360 440 L640 440 L640 620" stroke="white" stroke-width="16"/>'},
    "room": {"ground": 870, "svg": '<rect x="-90" y="140" width="1180" height="620" fill="sand"/>'
             + '<rect x="90" y="230" width="230" height="260" fill="sky"/><path d="M205 230 L205 490 M90 360 L320 360"/>'
             + '<rect x="-90" y="760" width="1180" height="220" fill="brown"/>'},
    "snow": {"ground": 830, "svg": _p("M-90 760 L190 380 L380 640 L590 330 L820 660 L940 520 L1090 740 L1090 990 L-90 990 Z", "purple")
             + _p("M190 380 L116 480 L170 470 L210 510 L262 480 Z M590 330 L506 456 L570 440 L620 490 L676 452 Z", "white")
             + _p("M-90 760 C200 720 600 800 1090 750 L1090 990 L-90 990 Z", "white")},
    "desert": {"ground": 830, "svg": _SUN + _p("M-90 760 C150 640 330 640 560 760 C730 650 900 660 1090 740 L1090 990 L-90 990 Z", "sand")
               + _p("M-90 840 C260 790 720 870 1090 820 L1090 990 L-90 990 Z", "orange")},
    "space": {"ground": 960, "svg": '<rect x="-90" y="60" width="1180" height="930" fill="navy"/>'
              + "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="yellow" stroke="none"/>' for x, y, r in
                        [(60, 160, 9), (230, 110, 6), (420, 190, 8), (640, 120, 6), (900, 170, 9), (960, 420, 7), (40, 520, 7),
                         (130, 860, 8), (560, 930, 6), (880, 850, 9)])},
    "underwater": {"ground": 880, "svg": '<rect x="-90" y="120" width="1180" height="870" fill="blue"/>'
                   + _p("M-90 880 C200 830 640 910 1090 860 L1090 990 L-90 990 Z", "sand")
                   + '<path d="M130 870 C90 780 170 740 130 650 M190 872 C160 800 220 770 190 710" stroke="#35C58A" stroke-width="20"/>'
                   + '<circle cx="820" cy="330" r="18" fill="sky"/><circle cx="860" cy="250" r="12" fill="sky"/>'},
}


def wanted(cfg: dict, made: int) -> bool:
    """Should the next video be drawn? (config: drawn)"""
    mode = str(cfg.get("drawn", "off")).lower()
    return mode in ("always", "true") or (mode == "alternate" and made % 2 == 0)


def library() -> dict:
    data = json.loads(LIBRARY.read_text())
    out = {k: v["body"] for k, v in data["icons"].items()
            if not SKIP.search(k) and not HEADS.search(k) and not re.search(r"<(use|filter|clipPath|mask|image)\b", v["body"])}
    if "bug" in out:
        out["caterpillar"] = out.pop("bug")   # that is what the drawing shows
    out.update({k: "" for k in OBJECTS})   # our own drawings, with wheels and propellers that turn
    return out


def resolve(name: str, lib: dict) -> str | None:
    """The drawing for a name (our moving version when there is one); None when nothing really matches."""
    key = _find(name, lib)
    return UPGRADE.get(key, key)


def _find(name: str, lib: dict) -> str | None:
    key = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")
    for k in (key, ALIASES.get(key, ""), key.rstrip("s"), ALIASES.get(key.rstrip("s"), "")):
        if k in lib:
            return k
    words = set(key.split("-"))
    best = sorted(((len(words & set(k.split("-"))) / len(words | set(k.split("-"))), -len(k), k) for k in lib), reverse=True)
    return best[0][2] if best and best[0][0] >= 0.6 else None


NEWS_RULES = """- This is REAL NEWS. Draw people only by their role (police officer, judge, scientist), never as a likeness of a real
  person, and never show someone doing something the line does not say. No jokes about victims, illness, war or accidents:
  there use neutral objects (a building, a document, a map). If blame or guilt is not certain, do not draw it as a fact.
"""


COVER_COLORS = ["yellow", "orange", "red", "pink", "purple", "blue", "teal", "green"]


def ask_storyboard(brain, script: dict, lib: dict, feedback: str = "", news: bool = False) -> list:
    lines = []
    for i, sc in enumerate(script["scenes"]):
        vis = sc["visual"]
        kind = vis.get("kind")
        note = ""
        if kind == "map":
            note = f"  [this scene is an animated MAP of {(vis.get('place') or {}).get('label', '')}: return no objects]"
        elif kind == "stat":
            note = f"  [the number {vis.get('value')} {vis.get('unit', '')} is shown big at the top]"
        lines.append(f'SCENE {i + 1}: "{sc["narration"]}"{note}')
    prompt = f"""You are the art director of a short animated explainer made of simple marker drawings on white paper.
For each scene choose what the viewer SEES while the narrator says the line. The picture must explain the sentence even
with the sound off: show the thing itself, who does what, cause and effect, a comparison.

VIDEO: {script['title']}
{chr(10).join(lines)}

You can only use drawings from this library, by their EXACT names (the "moving-..." ones have wheels, propellers or
hands that turn: prefer them):
{", ".join(sorted(lib))}

RULES
- 1 to 4 objects per scene, the most important one biggest. One clear idea per scene, no decoration.
- People: use the ones with a role or an action (man-office-worker, person-standing, woman-scientist, person-running).
- Every object must be named or clearly implied by the sentence. If the exact thing is not in the library, take the
  closest thing viewers will understand, never a random one. No object may give a false idea of the facts.
- NEVER use a drawing of a specific landmark, animal, flag, food or vehicle to stand for a different one (tokyo-tower is
  not the Tower of Pisa, a tiger is not a lion, a caterpillar is not a moth, a baby animal is not the adult,
  evergreen-tree is a fir: for a rainforest use deciduous-tree or palm-tree). Never use a metaphor that states something false (a sea wave or a storm
  is not an earthquake: use a house with motion "shake").
- Keep to the period: no modern city, cars or phones in a scene about the past ("city" is a modern skyline).
- "custom": if the MAIN SUBJECT of the video is not in the library (a landmark, an animal, an object), name it here in
  2-6 concrete words, e.g. "Leaning Tower of Pisa, tilted white round tower with arches"; then use it in the scenes as an
  object with "name": "custom" and also give "else": the exact name of a NEUTRAL library drawing to use if it cannot be
  drawn (e.g. "classical-building"). One custom drawing per video, "" when the library has everything. Never a person.
- Different scenes should look different: change backdrop, objects and motion.
- "backdrop": one of {list(BACKDROPS)}. Use "none" for ideas, comparisons and close-ups of objects.
- "where": "left", "center" or "right". "level": "ground" (stands on the ground) or "air" (flies, floats, hangs).
- "size": S, M, L or XL (only one XL, alone).
- "motion": one of {MOTIONS}. Vehicles and animals enter or cross; things appear with "pop"; "shake" for shock, "pulse"
  for the key object. Scene 1's main object always uses "slam".
- "count": 1-6 copies of the same object in a row (for "many", "a team", a comparison of quantities).
- "at": 0-0.7, when the object appears during the sentence; order them as they are named.
- "title": 0-4 words hand-written above the drawing (a year, a name, the key idea), "" when not needed. True to the line.
{NEWS_RULES if news else ""}- "kicker": 1-3 words above the headline of the video: the place, the date or the field (e.g. "TOKYO, JAPAN").
- "music": you are also the composer's ear. Choose the ONE track that fits this exact story: its subject, its period, its
  humour or seriousness, and how it should feel at the answer. Light and curious beats dramatic unless the story is
  grave; nothing jokey under victims, illness or conflict. Give the exact file name. Tracks:
{assemble.track_list()}
  Not these, just used: {", ".join(script.get("avoid_music") or []) or "-"}
- "cover": the picture people see BEFORE they tap, as a small tile. It must be about this video only and make them need
  the answer. "text": 2-6 words, at most 26 letters in all, not the title again: the oddest true detail, a number or a
  short question ("53-SECOND FLIGHT", "WHY IS IT PURPLE?"). It must be true. "hot": the one word that matters most.
  "main": the one drawing that shows the subject (exact library name, or "custom"). "extra": a second, small drawing
  that creates the surprise next to it, or "". "color": the background, one of {COVER_COLORS}, far from the main
  drawing's own colour{" and not " + ", ".join(script["avoid_colors"]) if script.get("avoid_colors") else ""}.
{feedback}
Return JSON: {{"kicker": "...", "custom": "", "music": "file.mp3", "cover": {{"text": "...", "hot": "...", "main": "...",
 "extra": "", "color": "..."}}, "scenes": [{{"backdrop": "...", "title": "...", "objects": [{{"name": "...", "where": "...",
 "level": "...", "size": "M", "motion": "...", "count": 1, "at": 0}}]}}]}} with exactly {len(script['scenes'])} scenes, in order."""
    data = brain.ask(prompt, temperature=0.5)
    script["music"] = str(data.get("music") or "").strip()
    script["cover_plan"] = data.get("cover") if isinstance(data.get("cover"), dict) else {}
    script["custom"] = str(data.get("custom") or "").strip()[:90]
    script["kicker"] = str(data.get("kicker") or "").strip()[:28]
    return [s for s in data.get("scenes", []) if isinstance(s, dict)]


def draw_custom(brain, what: str) -> dict | None:
    """One drawing made by the AI for the video's main subject. Kept only if another look at the finished picture, by an
    AI that is not told what it should be, recognises it."""
    prompt = f"""Draw this as a simple, instantly recognisable cartoon in SVG shapes: {what}.
- Box: 400 wide, 400 high; the drawing fills it (margin 15). Seen from its most typical side, facing right.
- ONLY the subject, cut out like a sticker: no background, no sky, sun, clouds, ground, frame or scenery.
- 8 to 24 shapes from back to front, only <path>, <rect>, <circle>, <ellipse>, <polygon>, <line>, <g transform>. No text.
- Get the silhouette and the proportions right first, then the 3-5 details that make it unmistakable.
- fill is one of these names only: red orange yellow green teal blue navy purple pink brown sand skin grey dark sky white
  none. Do not write stroke colours or widths: black outlines are added automatically. Large plain areas; no tiny or repeated small shapes (they turn into black blots).
Return JSON: {{"svg": "<path .../>..."}}"""
    try:
        import cairosvg
        from google.genai import types
        svg = str(brain.ask(prompt, temperature=0.4).get("svg") or "")
        svg = re.sub(r"</?svg[^>]*>", "", svg)
        if svg.count("<") < 6 or len(svg) > 14000:
            raise ValueError("no usable drawing")
        colours = {"sand": "#F6DDA6", "skin": "#F5C39B", "dark": "#4A4E5C", "sky": "#CFEBFF"}
        page = re.sub(r'fill="(sand|skin|dark|sky)"', lambda m: f'fill="{colours[m[1]]}"', svg)
        png = cairosvg.svg2png(bytestring=(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="512" height="512"><rect width="400" height="400" '
            f'fill="white"/><g stroke="#17171C" stroke-width="5" stroke-linejoin="round" fill="none">{page}</g></svg>').encode())
        seen = brain._ask_gemini(['What is in this drawing? Name the most specific thing you recognise, and list anything that looks '
                                  'broken or confusing. Return JSON: {"name": "...", "quality": <0-10>}',
                                  types.Part.from_bytes(data=png, mime_type="image/png")], temperature=0.0, patience=120)
        verdict = brain.ask(f'A drawing was meant to show: "{what}". Someone who was not told this saw: "{seen.get("name")}". Is it the '
                            'same thing (a slightly more general name is fine, a different thing is not)? '
                            'Return JSON: {"same": true or false}', temperature=0.0)
        ok = str(verdict.get("same")).lower() == "true" and float(seen.get("quality") or 0) >= 6
        log(f"  custom drawing of '{what}': seen as '{seen.get('name')}' (quality {seen.get('quality')}): {'used' if ok else 'not used'}")
        return {"w": 400, "h": 400, "svg": svg, "parts": []} if ok else None
    except Exception as exc:
        log(f"  custom drawing skipped: {str(exc)[:140]}")
        return None


def _layers(plan: dict, lib: dict, first: bool, has_top: bool, custom: dict | None = None) -> tuple:
    """Objects of one scene -> placed layers. Returns (layers, names that were not found)."""
    back = plan.get("backdrop") if plan.get("backdrop") in BACKDROPS else "none"
    spec = BACKDROPS[back]
    out, missing = [], []
    if spec["svg"]:
        out.append({"id": "back", "svg": spec["svg"], "motion": "none"})
    lanes = {"ground": [], "air": []}
    for o in (plan.get("objects") or [])[:4]:
        is_custom = isinstance(o, dict) and str(o.get("name", "")).lower() == "custom"
        if is_custom and not custom:
            o = {**o, "name": o.get("else") or ""}
        key = "custom" if is_custom and custom else resolve(o.get("name", ""), lib) if isinstance(o, dict) else None
        if not key:
            missing.append(str(o.get("name") if isinstance(o, dict) else o))
            continue
        try:
            count = min(6, max(1, int(o.get("count") or 1)))
            at = min(0.7, max(0.0, float(o.get("at") or 0)))
        except (TypeError, ValueError):
            count, at = 1, 0.0
        lane = "air" if str(o.get("level")) == "air" else "ground"
        size = SIZES.get(str(o.get("size", "M")).upper(), 310)
        motion = o.get("motion") if o.get("motion") in MOTIONS else "pop"
        for c in range(count):
            lanes[lane].append({"key": key, "size": size if count == 1 else min(size, 300), "motion": motion,
                                "at": min(0.75, at + c * 0.06), "order": WHERE.get(str(o.get("where")), 1) + c * 0.01})
    both = bool(lanes["ground"]) and bool(lanes["air"])
    if back == "none" and not both:          # white paper: one row in the middle
        lanes = {"ground": lanes["ground"] + lanes["air"], "air": []}
    arrivals = [x["at"] for items in lanes.values() for x in items]
    for x in (x for items in lanes.values() for x in items):   # something is on screen from the first instant
        x["at"] = max(0.0, x["at"] - min(arrivals))
    seen_first = False
    top = 230 if has_top else 60
    for lane, items in lanes.items():
        if not items:
            continue
        items.sort(key=lambda x: x["order"])
        room = (spec["ground"] - top) * (0.52 if both else 0.95)
        total = sum(x["size"] for x in items) + 24 * (len(items) - 1)
        k = min(1.5, 960 / total, room / max(x["size"] for x in items))   # fill the picture: small drawings look empty
        if len(items) == 1 and not both and first:
            k = min(room / items[0]["size"], 640 / items[0]["size"])   # the opening object fills the picture
        total *= k
        # a single object, or a full row, is centred; two or three keep to their sides
        gap = 24 * k if total > 700 or len(items) == 1 else (900 - sum(x["size"] * k for x in items)) / (len(items) + 1)
        x = (1000 - (sum(i["size"] * k for i in items) + gap * (len(items) - 1))) / 2
        if len(items) == 1 and items[0]["order"] != 1 and back != "none":
            x = 90 if items[0]["order"] < 1 else 910 - items[0]["size"] * k
        for it in items:
            s = it["size"] * k
            if lane == "air":
                y = top + max(0, (room - s) / 2)
            elif back == "none":
                y = top + (spec["ground"] - top - s) * (0.92 if both else 0.5)
            else:
                y = spec["ground"] - s * 0.94
            motion = it["motion"]
            if first and not seen_first:
                motion, it["at"] = "slam", 0.0
                seen_first = True
            elif first and motion == "slam":
                motion = "pop"
            own = custom if it["key"] == "custom" else OBJECTS.get(it["key"])
            if own:   # drawn in its own box: scale it to the size, standing on the same line
                scale = min(s / own["w"], s / own["h"]) * (1.25 if own["w"] > own["h"] * 1.5 else 1.0)
                w, h = own["w"] * scale, own["h"] * scale
                base = y + s * (0.94 if back != "none" and lane == "ground" else 0.5 + h / s / 2)
                out.append({"id": f"o{len(out)}", "svg": own["svg"], "parts": own["parts"], "name": it["key"],
                            "size": own["w"], "flip": motion in ("enter-right", "cross-left"),   # ours face right
                            "place": [round(x + (s - w) / 2), round(base - h), round(scale, 3)], "motion": motion,
                            "at": round(it["at"], 2), "pivot": [round(own["w"] / 2), round(own["h"] / 2)]})
                x += s + gap
                continue
            out.append({"id": f"o{len(out)}", "emoji": lib[it["key"]], "size": round(s), "name": it["key"],
                        "flip": motion in ("enter-left", "cross-right"),   # library vehicles and animals face left
                        "place": [round(x), round(y), 1], "motion": motion, "at": round(it["at"], 2),
                        "pivot": [round(s / 2), round(s if motion == "sway" else s / 2)], "svg": ""})
            x += s + gap
    return out, missing


REGIONS = {"africa", "europe", "asia", "north america", "south america", "america", "the americas", "latin america", "oceania",
           "antarctica", "arctic", "middle east", "the middle east", "world", "earth", "global", "worldwide", "space",
           "sub-saharan africa", "southeast asia", "the tropics", "tropics", "atlantic ocean", "pacific ocean", "indian ocean"}


def _short(label: str, limit: int = 16) -> str:
    """A place name that fits on the map, cut between words ("Singapore Changi Airport" -> "Singapore Changi")."""
    words = label.split()
    while len(words) > 1 and len(" ".join(words)) > limit:
        words.pop()
    return " ".join(words)[:22]


def add_map(script: dict) -> None:
    """A story with a known place gets one map that draws itself (never in scene 1): in the scene that names the place,
    otherwise in scene 2, where the viewer wonders where this happens."""
    place, scenes = script.get("place"), script["scenes"]
    if not isinstance(place, dict) or not place.get("country") or len(scenes) < 4 \
            or any(s["visual"].get("kind") == "map" for s in scenes):
        return
    label = str(place.get("label") or "").lower()
    if re.sub(r"[^a-z ]", "", label).strip() in REGIONS or not label:      # "Africa" is not a point in one country
        return
    names = [w for w in re.split(r"[^\w']+", f"{label} {place['country']}".lower()) if len(w) > 3]
    said = " ".join([script.get("title", ""), script.get("description", "")] + [s["narration"] for s in scenes]).lower()
    if not any(n[:5] in said for n in names):       # the story never says where: a map would only confuse
        return
    free = [i for i in range(1, len(scenes)) if scenes[i]["visual"].get("kind") != "stat"]
    named = [i for i in free if any(n in scenes[i]["narration"].lower() for n in names)]
    if free:
        i = (named or free)[0]
        scenes[i]["visual"] = {**scenes[i]["visual"], "kind": "map", "place": place}


def storyboard(brain, script: dict, news: bool = False) -> list | None:
    """Drawn scenes for the whole script, or None when the AI's plan cannot be drawn (the caller uses the usual style)."""
    lib = library()
    original = [dict(s["visual"]) for s in script["scenes"]]
    add_map(script)
    scenes = _storyboard(brain, script, lib, news)
    if not scenes:   # the usual style takes over: give it back its own pictures
        for s, v in zip(script["scenes"], original):
            s["visual"] = v
    return scenes


def _storyboard(brain, script: dict, lib: dict, news: bool) -> list | None:
    n = len(script["scenes"])
    best, feedback, custom, tried = None, "", None, ""
    started = time.time()   # when the free AI is overloaded every answer can take minutes: never risk the whole run
    for attempt in range(2):
        try:
            plans = ask_storyboard(brain, script, lib, feedback, news)
        except Exception as exc:
            log(f"  drawn style: no plan ({str(exc)[:120]})")
            return best
        if len(plans) != n:
            feedback = f"Your last answer had {len(plans)} scenes instead of {n}. Fix it.\n"
            continue
        if script.get("custom") and script["custom"] != tried and not brain._gemini_down and time.time() - started < 240:
            tried = script["custom"]
            custom = draw_custom(brain, tried)
        script["custom_drawing"] = custom
        scenes, missing, empty = [], [], []
        for i, (sc, plan) in enumerate(zip(script["scenes"], plans)):
            vis = sc["visual"]
            title = "" if i == 0 or vis.get("kind") == "map" else str(plan.get("title") or "").strip()[:30]
            if vis.get("kind") == "map" and isinstance(vis.get("place"), dict) and vis["place"].get("country"):
                pl = vis["place"]
                scenes.append({"title": title, "map": {"country": pl["country"], "color": ["yellow", "green", "orange"][i % 3],
                               "pins": [{"label": _short(str(pl.get("label") or "").split(",")[0]),
                                         "lat": float(pl.get("lat") or 0), "lon": float(pl.get("lon") or 0)}]}})
                continue
            number = None
            raw = str(vis.get("value", "")).replace(",", "").strip()
            if vis.get("kind") == "stat" and re.fullmatch(r"\d+(\.\d+)?", raw):
                if re.fullmatch(r"(1[0-9]|20)\d\d", raw):
                    title = raw                       # a year is written, not counted
                elif float(raw) < 1e6:
                    number, title = {"value": float(raw), "unit": str(vis.get("unit") or "")[:14]}, ""
            layers, lost = _layers(plan, lib, i == 0, bool(number) or (i == 0 and len(script["title"]) > 44), custom)
            missing += lost
            if not any(x.get("name") for x in layers):
                empty.append(i + 1)
            scene = {"title": title, "layers": layers}
            if number:
                scene["number"] = number
            scenes.append(scene)
        log("  drawn style: " + " | ".join(
            f"{i + 1}: " + ("map" if s.get("map") else "+".join(x["name"] for x in s["layers"] if x.get("name")) or "EMPTY")
            for i, s in enumerate(scenes)))
        if not empty:
            best = scenes
            if not missing or time.time() - started > 300:
                return scenes
        feedback = (f"These names are NOT in the library, replace them: {missing}. " if missing else "") + \
                   (f"Scenes without any drawing: {empty}." if empty else "") + "\n"
    return best


def _cover_lines(text: str) -> list:
    """2-6 words in 1-3 lines of similar length (a longer title: up to 4 lines)."""
    words = text.split()
    if len(text) > 36:
        lines, limit = [""], max(13, len(text) // 4 + 3)
        for w in words:
            if lines[-1] and len(lines[-1]) + 1 + len(w) > limit:
                lines.append("")
            lines[-1] = (lines[-1] + " " + w).strip()
        return lines
    if len(words) == 1 or len(text) <= 9:
        return [text]
    options = []
    n = len(words)
    for a in range(1, n + 1):
        for b in range(a, n + 1):
            lines = [" ".join(x) for x in (words[:a], words[a:b], words[b:]) if x]
            options.append((max(map(len, lines)) + 5.5 * len(lines), lines))
    return min(options, key=lambda o: o[0])[1]


def check_cover(brain, script: dict, text: str) -> str:
    """The cover is read alone, without the video: it must be true and must not be understood in another way.
    (Dec 23 2026: "20 PEOPLE LEFT" for 20 people who left a forest reads as "only 20 are left alive".)
    Returns the text, a corrected one, or "" (then the title's words are used)."""
    told = " ".join(s["narration"] for s in script["scenes"])
    for _ in range(2):
        try:
            res = brain.ask(f"""You check the words printed on a video's cover. People read them ALONE, before watching.
COVER WORDS: {text}
VIDEO TITLE: {script['title']}
WHAT THE VIDEO SAYS (all of it is verified): {told}

Reject the cover words if anyone could reasonably read in them something the video does not say: a wrong meaning, a
double meaning, a bigger or more certain claim, a number about something else, a death or a crime that did not happen,
or something disrespectful to the people in the story. Think of the most natural reading for someone in a hurry.
If you reject, write better ones: 2-6 words, at most 26 letters in all, true, clear, and still making people curious
(a short honest question works well).
Return JSON: {{"natural_reading": "...", "ok": true or false, "better": ""}}""", temperature=0.0)
        except Exception as exc:
            log(f"  cover words could not be checked ({str(exc)[:80]}): using the title")
            return ""
        if str(res.get("ok")).lower() == "true":
            return text
        log(f"  cover words refused: {text!r} (reads as: {str(res.get('natural_reading'))[:90]})")
        text = str(res.get("better") or "").strip()
        if not text:
            return ""
    return ""


def cover(cfg: dict, script: dict, scenes: list | None, out_path: str, number: int, brain=None) -> dict | None:
    """A new picture for this video's cover: its own words, subject, colour and layout. None if it cannot be made
    (then YouTube and Instagram show a frame of the video, as before)."""
    from . import render
    try:
        plan = script.get("cover_plan") or {}
        lib = library()
        text = re.sub(r"[^\w\s'’$€£%°&?!.,:\-]", "", str(plan.get("text") or "")).strip().upper()
        if text and brain:
            text = re.sub(r"[^\w\s'’$€£%°&?!.,:\-]", "", check_cover(brain, script, text)).strip().upper()
        if not text or len(text) > 34:
            text = re.sub(r"[^\w\s'’$€£%°&?!.,:\-]", "", script["title"]).strip().upper()   # the whole title: never cut a meaning in two
        lines = _cover_lines(text)
        hot = re.sub(r"\W", "", str(plan.get("hot") or "")).upper()
        hot_line = next((i for i, l in enumerate(lines) if hot and hot in re.sub(r"[^\w ]", "", l)), len(lines) - 1)
        custom = script.get("custom_drawing")

        def layer(name: str, box: tuple, flip: bool = False) -> dict | None:
            x, y, s = box
            key = "custom" if str(name).lower() == "custom" and custom else resolve(name, lib) if name else None
            own = custom if key == "custom" else OBJECTS.get(key or "")
            if own:
                k = min(s / own["w"], s / own["h"]) * (1.12 if own["w"] > own["h"] * 1.4 else 1.0)
                return {"id": f"c{x}", "svg": own["svg"], "parts": own["parts"], "size": own["w"], "flip": flip,
                        "place": [round(x + (s - own["w"] * k) / 2), round(y + (s - own["h"] * k) / 2), round(k, 3)], "motion": "none"}
            if key:
                return {"id": f"c{x}", "svg": "", "emoji": lib[key], "size": s, "flip": flip, "place": [x, y, 1], "motion": "none",
                        "pivot": [s // 2, s // 2]}
            return None
        first = next((x.get("name") for sc in scenes or [] for x in sc.get("layers") or [] if x.get("name")), "")
        main = layer(plan.get("main") or "", (60, 60, 880)) or layer(first, (60, 60, 880))
        extra = layer(plan.get("extra") or "", (690, 640, 360))
        the_map = None if main else next((sc["map"] for sc in scenes or [] if sc.get("map")), None)
        if not main and not the_map:
            raise RuntimeError("no subject to draw")
        used = script.get("avoid_colors") or []
        color = plan.get("color") if plan.get("color") in COVER_COLORS else ""
        if not color or color in used[-1:]:
            free = [c for c in COVER_COLORS if c not in used] or COVER_COLORS
            color = free[number % len(free)]
        props = {"channel": cfg["channel_name"], "kicker": script.get("kicker") or "", "lines": lines, "hot": hot_line,
                 "color": color, "layout": number % 3}
        props.update({k: v for k, v in (("main", main), ("extra", extra), ("map", the_map)) if v})
        render.still(props, out_path)
        log(f"  cover: {' / '.join(lines)} on {color} ({plan.get('main') or first})")
        return {"path": out_path, "color": color, "text": text}
    except Exception as exc:
        log(f"  cover skipped: {str(exc)[:200]}")
        return None


def recent(history: list) -> dict:
    """What the last videos used, so that the next one sounds and looks different."""
    last = [h for h in history if h.get("video_id")][-6:]
    return {"avoid_music": [h["music"] for h in last if h.get("music")][-5:],
            "avoid_colors": [h["cover_color"] for h in last if h.get("cover_color")][-3:]}


def build_props(cfg: dict, script: dict, scenes: list, timings: list, words: list, audio: str, duration: float) -> dict:
    title = re.sub(r"[^\w\s'’\"$€£%&?!.,:;()\-–/]", "", script["title"]).strip()
    return {
        "channel": cfg["channel_name"], "kicker": script.get("kicker") or script.get("label") or ("World Explained" if script.get("category") == "explained" else "In the news"),
        "headline": title, "audio": audio, "duration": round(duration, 3),
        "scenes": [{**s, "start": round(t["start"], 3), "end": round(t["end"], 3)} for s, t in zip(scenes, timings)],
        "words": [{"text": w["word"], "start": round(w["start"], 3), "end": round(w["end"], 3)} for ws in words for w in ws],
        "emphasis": [w for e in script.get("emphasis", []) for w in str(e).split()],
    }


CREDIT = "Drawings: World in a Shot and Microsoft Fluent Emoji (MIT), restyled. Maps: Natural Earth."
STYLE_TAG = "drawn-v1"
