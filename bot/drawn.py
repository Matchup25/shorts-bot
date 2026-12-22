"""Drawn style (Dec 22 2026): marker drawings on white paper that move, for World Explained.

The AI never draws: it only chooses, for every scene, a backdrop, a few objects from a free library (Microsoft Fluent
Emoji, MIT licence) and how they move. Fixed code turns them into marker drawings and places them, so nothing can
overlap or look broken. Maps come from Natural Earth. The result feeds the Remotion composition "IllustratedShort".
"""
import json
import math
import re

from .util import ROOT, log

LIBRARY = ROOT / "video" / "node_modules" / "@iconify-json" / "fluent-emoji-flat" / "icons.json"
SKIP = re.compile(r"(-(dark|light|medium|medium-dark|medium-light)$)|button|-sign$|arrow|flag|keycap|zodiac|"
                  r"^(aries|taurus|gemini|cancer|leo|virgo|libra|scorpius|sagittarius|capricorn|aquarius|pisces)$|"
                  r"cigarette|middle-finger|pistol|syringe|kiss|heart-on|couple|bikini|underwear")
# Drawings of a head alone look odd standing on the ground: full or half figures instead.
HEADS = re.compile(r"^(person|man|woman|boy|girl|baby|older-person)(-(bald|beard|blonde-hair|curly-hair|red-hair|white-hair))?$|"
                   r"-face$|^face-|^(man|woman|person)-(wearing-turban|with-veil|with-skullcap|with-crown)$")
ALIASES = {"man": "man-standing", "woman": "woman-standing", "person": "person-standing", "people": "person-standing",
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
              + _p("M-90 800 C250 770 700 830 1090 790 L1090 990 L-90 990 Z", "teal")},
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
SOFT_ENTRY = {"none": "hills"}


def library() -> dict:
    data = json.loads(LIBRARY.read_text())
    return {k: v["body"] for k, v in data["icons"].items()
            if not SKIP.search(k) and not HEADS.search(k) and not re.search(r"<(use|filter|clipPath|mask|image)\b", v["body"])}


def resolve(name: str, lib: dict) -> str | None:
    """The library drawing for a name; None when nothing really matches."""
    key = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")
    for k in (key, ALIASES.get(key, ""), key.rstrip("s"), ALIASES.get(key.rstrip("s"), "")):
        if k in lib:
            return k
    words = set(key.split("-"))
    best = sorted(((len(words & set(k.split("-"))) / len(words | set(k.split("-"))), -len(k), k) for k in lib), reverse=True)
    return best[0][2] if best and best[0][0] >= 0.5 else None


def ask_storyboard(brain, script: dict, lib: dict, feedback: str = "") -> list:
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

You can only use drawings from this library, by their EXACT names:
{", ".join(sorted(lib))}

RULES
- 1 to 4 objects per scene, the most important one biggest. One clear idea per scene, no decoration.
- People: use the ones with a role or an action (man-office-worker, person-standing, woman-scientist, person-running).
- Every object must be named or clearly implied by the sentence. If the exact thing is not in the library, take the
  closest thing viewers will understand, never a random one. No object may give a false idea of the facts.
- Different scenes should look different: change backdrop, objects and motion.
- "backdrop": one of {list(BACKDROPS)}. Use "none" for ideas, comparisons and close-ups of objects.
- "where": "left", "center" or "right". "level": "ground" (stands on the ground) or "air" (flies, floats, hangs).
- "size": S, M, L or XL (only one XL, alone).
- "motion": one of {MOTIONS}. Vehicles and animals enter or cross; things appear with "pop"; "shake" for shock, "pulse"
  for the key object. Scene 1's main object always uses "slam".
- "count": 1-6 copies of the same object in a row (for "many", "a team", a comparison of quantities).
- "at": 0-0.7, when the object appears during the sentence; order them as they are named.
- "title": 0-4 words hand-written above the drawing (a year, a name, the key idea), "" when not needed. True to the line.
- "kicker": 1-3 words above the headline of the video: the place, the date or the field (e.g. "TOKYO, JAPAN").
{feedback}
Return JSON: {{"kicker": "...", "scenes": [{{"backdrop": "...", "title": "...", "objects": [{{"name": "...", "where": "...",
 "level": "...", "size": "M", "motion": "...", "count": 1, "at": 0}}]}}]}} with exactly {len(script['scenes'])} scenes, in order."""
    data = brain.ask(prompt, temperature=0.5)
    script["kicker"] = str(data.get("kicker") or "").strip()[:28]
    return [s for s in data.get("scenes", []) if isinstance(s, dict)]


def _layers(plan: dict, lib: dict, first: bool, has_top: bool) -> tuple:
    """Objects of one scene -> placed layers. Returns (layers, names that were not found)."""
    back = plan.get("backdrop") if plan.get("backdrop") in BACKDROPS else "none"
    spec = BACKDROPS[back]
    out, missing = [], []
    if spec["svg"]:
        out.append({"id": "back", "svg": spec["svg"], "motion": "none"})
    lanes = {"ground": [], "air": []}
    for o in (plan.get("objects") or [])[:4]:
        key = resolve(o.get("name", ""), lib) if isinstance(o, dict) else None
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
    seen_first = False
    top = 230 if has_top else 60
    for lane, items in lanes.items():
        if not items:
            continue
        items.sort(key=lambda x: x["order"])
        room = (spec["ground"] - top) * (0.52 if both else 0.95)
        total = sum(x["size"] for x in items) + 24 * (len(items) - 1)
        k = min(1.0, 980 / total, room / max(x["size"] for x in items))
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
            out.append({"id": f"o{len(out)}", "emoji": lib[it["key"]], "size": round(s), "name": it["key"],
                        "flip": motion in ("enter-left", "cross-right"),   # library vehicles and animals face left
                        "place": [round(x), round(y), 1], "motion": motion, "at": round(it["at"], 2),
                        "pivot": [round(s / 2), round(s if motion == "sway" else s / 2)], "svg": ""})
            x += s + gap
    return out, missing


def storyboard(brain, script: dict) -> list | None:
    """Drawn scenes for the whole script, or None when the AI's plan cannot be drawn (the caller uses the usual style)."""
    lib = library()
    n = len(script["scenes"])
    best, feedback = None, ""
    for attempt in range(2):
        try:
            plans = ask_storyboard(brain, script, lib, feedback)
        except Exception as exc:
            log(f"  drawn style: no plan ({str(exc)[:120]})")
            return best
        if len(plans) != n:
            feedback = f"Your last answer had {len(plans)} scenes instead of {n}. Fix it.\n"
            continue
        scenes, missing, empty = [], [], []
        for i, (sc, plan) in enumerate(zip(script["scenes"], plans)):
            vis = sc["visual"]
            title = "" if i == 0 else str(plan.get("title") or "").strip()[:30]
            if vis.get("kind") == "map" and isinstance(vis.get("place"), dict) and vis["place"].get("country"):
                pl = vis["place"]
                scenes.append({"title": title, "map": {"country": pl["country"], "color": ["yellow", "green", "orange"][i % 3],
                               "pins": [{"label": str(pl.get("label") or "").split(",")[0][:18],
                                         "lat": float(pl.get("lat") or 0), "lon": float(pl.get("lon") or 0)}]}})
                continue
            number = None
            raw = str(vis.get("value", "")).replace(",", "").strip()
            if vis.get("kind") == "stat" and re.fullmatch(r"\d+(\.\d+)?", raw):
                if re.fullmatch(r"(1[0-9]|20)\d\d", raw):
                    title = raw                       # a year is written, not counted
                elif float(raw) < 1e6:
                    number, title = {"value": float(raw), "unit": str(vis.get("unit") or "")[:14]}, ""
            layers, lost = _layers(plan, lib, i == 0, bool(number) or (i == 0 and len(script["title"]) > 44))
            missing += lost
            if not any(x.get("emoji") for x in layers):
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
            if not missing:
                return scenes
        feedback = (f"These names are NOT in the library, replace them: {missing}. " if missing else "") + \
                   (f"Scenes without any drawing: {empty}." if empty else "") + "\n"
    return best


def build_props(cfg: dict, script: dict, scenes: list, timings: list, words: list, audio: str, duration: float) -> dict:
    title = re.sub(r"[^\w\s'’\"$€£%&?!.,:;()\-–/]", "", script["title"]).strip()
    return {
        "channel": cfg["channel_name"], "kicker": script.get("kicker") or script.get("label") or "World Explained",
        "headline": title, "audio": audio, "duration": round(duration, 3),
        "scenes": [{**s, "start": round(t["start"], 3), "end": round(t["end"], 3)} for s, t in zip(scenes, timings)],
        "words": [{"text": w["word"], "start": round(w["start"], 3), "end": round(w["end"], 3)} for ws in words for w in ws],
        "emphasis": [w for e in script.get("emphasis", []) for w in str(e).split()],
    }


CREDIT = "Drawings: Microsoft Fluent Emoji (MIT), restyled. Maps: Natural Earth."
