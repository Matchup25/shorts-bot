"""Cartoon stories (Dec 29 2026, the channel owner's choice for ALL Shorts): 45-60 second animated stories with a hero,
steps, a counter (age, year, hour...) and a joke at the end. This module proposes the ideas and writes the script;
bot/cartoon.py turns it into pictures. Facts come from encyclopedia articles and pass the same fact-check as before.
"""
import datetime as dt
import json
import re

from .brain import MOOD_RULE, _normalise_script
from .util import DATA, log

FORMATS = {
    "path": ("How to become X: the whole climb, step by step, told to \"you\" as if it were a recipe", "STEP or AGE"),
    "survive": ("What happens if / how long would you last: you do something extreme, stage after stage", "HOUR, DAY or MINUTE"),
    "day": ("A day in the life of X (often in the past): from waking up to going to bed", "the TIME, e.g. 6 AM"),
    "person": ("The true, unbelievable story of a person who is no longer alive", "YEAR"),
    "origin": ("How something everybody uses came to be: the accident, the fight or the odd idea behind it", "YEAR"),
    "journey": ("The journey of a thing (a suitcase, a coffee bean, a letter), told as if it were alive", "STEP or DAY"),
    "rules": ("The strange rules of X (a job, a palace, a sport, a country), one worse than the other", "RULE"),
}


def topics(brain, done: list, rubric: dict | None = None, occasions: list | None = None, seasonal_ok: bool = True,
           examples: str = "", recent_formats: list | None = None, avoid: list | None = None) -> list:
    """Ideas for the next story, best first (same fields as brain.curiosity_topics, plus "format")."""
    focus = f"THIS WEEK'S SUBJECT: every idea must be about {rubric.get('about')}.\n" if rubric else ""
    season = (f"Today is {dt.date.today():%B} {dt.date.today().day}. Coming up: {'; '.join(occasions)}. Make 2 of the 10 ideas "
              "about one of these occasions and mark them \"seasonal\": true.\n" if occasions and seasonal_ok and not rubric else "")
    worked = (f"WHAT OUR VIEWERS WATCHED MOST AND LEAST (older formats, use it for the subjects):\n{examples}\n" if examples else "")
    kinds = "\n".join(f'- "{k}": {v[0]}. Counter: {v[1]}.' for k, v in FORMATS.items())
    prompt = f"""Propose 10 ideas for funny animated YouTube Shorts of 45-60 seconds: tiny cartoon stories with a hero, clear stages,
rising trouble and a last-second joke, where every fact is true.
{focus}FORMATS
{kinds}
{season}{worked}
THE STRANGER TEST: somebody anywhere in the world, who knows nothing about it, reads the title and thinks "wait, HOW?".
- Everybody already knows the thing (the Pope, an astronaut, a king, a submarine, a passport, a pizza, sleep, a shark),
  nobody knows the steps. Status, power, danger, money, survival, secret rules and absurd jobs work best.
- The story must have at least 6 stages that can be DRAWN, in at least 4 DIFFERENT places, with people (or an animal hero) doing things, and a
  clear end. No abstract physics, no story that stays in one place.
- Specific beats broad: "What a Roman soldier did all day" beats "Life in ancient Rome".
Every idea must be explainable from one English Wikipedia article with plenty of concrete facts: name its exact title.
Never a story built around somebody's death, accident, illness, grave or suffering, and never slavery, executions or disasters: this is a funny channel.
Never: breaking news, politicians or celebrities who are alive, current wars, terrorism, sexual content, suicide, drugs, crimes
against real private people, medical advice, anything dangerous that children could copy, jokes about a religion or a people.
{"Use formats other than these, just used, for most ideas: " + ", ".join(recent_formats) + "." if recent_formats else "Mix the formats."}
Not these subjects, refused for policy reasons: {"; ".join(avoid or []) or "-"}
Already done, never again, not even reworded: {"; ".join(done[-120:]) or "(none)"}
Order them from the most to the least likely to stop a thumb.
Return JSON: {{"topics": [{{"topic": "<the working title>", "format": "<one of {list(FORMATS)}>", "theme": "<one or two words>",
 "seasonal": false, "wikipedia": "<exact English Wikipedia article title>", "query": "<2-4 words people type on YouTube>",
 "why": "<why nobody can scroll past it, max 12 words>"}}]}}"""
    res = brain.ask_best(prompt, temperature=0.95)
    out = [t for t in res.get("topics", []) if isinstance(t, dict) and t.get("topic")]
    for t in out:
        t["format"] = t.get("format") if t.get("format") in FORMATS else "path"
    return out


# ideas not used yet: one list of ten lasts two or three days, which saves the daily allowance of the strong AI models
BANK = DATA / "story_ideas.json"


def _bank() -> dict:
    try:
        return json.loads(BANK.read_text())
    except (OSError, ValueError):
        return {}


def bank_take(rubric: str, done: set) -> list:
    b = _bank()
    fresh = b.get("date", "") >= (dt.date.today() - dt.timedelta(days=4)).isoformat()
    left = [t for t in b.get("ideas", []) if re.sub(r"[^a-z0-9]+", " ", t["topic"].lower()).strip() not in done]
    return left if fresh and b.get("rubric") == rubric else []


def bank_keep(rubric: str, ideas: list) -> None:
    BANK.write_text(json.dumps({"date": dt.date.today().isoformat(), "rubric": rubric, "ideas": ideas}, indent=1, ensure_ascii=False))


def bank_drop(used: list) -> None:
    b = _bank()
    if b:
        b["ideas"] = [t for t in b.get("ideas", []) if t["topic"] not in used]
        BANK.write_text(json.dumps(b, indent=1, ensure_ascii=False))


# Written for this channel: it shows the tone and the rhythm, never the subject.
EXAMPLE = """Here's how to become an astronaut. | Step one. Be five years old, and tell everyone you're going to space. Everyone laughs. |
Next, you need American citizenship, and a master's degree in science, tech, engineering, or math. Yes. Math. |
Then, work in your field for three years. Or, fly jets for a thousand hours. Guess which one looks cooler. |
Now, apply. Last time, more than eight thousand people did. NASA picked ten. |
Got in? Amazing! Now train for two years, and practice your spacewalks at the bottom of a giant pool. |
And then, you wait. Sometimes, for years. | Finally! Three. Two. One. Congratulations! You're in space!
And your very important mission today? Fixing the toilet."""


def write(brain, topic: dict, sources: list, feedback: str = "", words: tuple = (128, 146)) -> dict:
    kind = topic.get("format") if topic.get("format") in FORMATS else None
    how = (f'FORMAT: "{kind}". {FORMATS[kind][0]}.' if kind else
           "FORMAT: choose the best one: " + " / ".join(f'"{k}" ({v[0]})' for k, v in FORMATS.items()))
    source_block = "\n\n".join(f"SOURCE {i + 1} ({s['source']}): {s['title']}\n{s['text'][:11000]}" for i, s in enumerate(sources))
    fix = f"\nYour previous draft was rejected. Fix exactly this and keep the rest:\n{feedback}\n" if feedback else ""
    prompt = f"""Write the narration of a funny animated YouTube Short of 45-60 seconds.
SUBJECT: {topic['topic']}
{how}
{fix}
A narrator with a dry, friendly sense of humour walks "you" (or the hero) through the story, stage after stage, as if the most
absurd things were completely normal. Here is the tone and the rhythm (another subject, do not copy its sentences or jokes):
{EXAMPLE}

THE STORY
- Exactly 8 scenes, one per stage; {words[0]}-{words[1]} words in all, 12-22 per scene. This length is essential.
- Scene 1 (max 14 words) promises the whole story at once: what you are going to become, survive or find out. No greeting, no date first.
- Every following scene moves the story ONE stage forward in time and makes things better or worse for the hero. Each one has a
  concrete, checkable fact from the sources and most have a short dry aside after it ("Yes. Math.", "He was not invited.").
- Scene 4 or 5 turns the story: a problem, a price, something the viewer did not see coming.
- Scene 8 pays off scene 1 and then drops the last joke in its final 3-6 words: an ironic TRUE detail, a call-back, or how
  little the hero gets in the end. It must land without explanation.
- Short spoken sentences (3-12 words), present tense, active verbs, everyday words. Contractions. No lists of names, no dates nobody
  can picture (one or two years at most), no jargon. Read it aloud in your head: it must sound like a person telling a story.
- Every sentence must show something that can be DRAWN: a person doing something somewhere.
- Never: "but wait", "you won't believe", "fun fact", "little did he know", "the rest is history", "imagine", em dashes, emojis.

TRUTH
- Facts, numbers, names and the order of events only from the sources. No invented events, quotes, reasons or numbers.
- A joke is allowed only when nobody could take it for a fact (an obvious exaggeration, a reaction, an aside). It must never
  change what happened, and never laugh at victims, illness, a religion, a people, a body or a poor person.
- If only one country does it that way, name the country. If the sources are not sure, say "probably" or "legend says".
- A legend, a poem, a novel or a film is NOT history: leave it out, or say clearly that it is a legend.
- Family friendly: no beheadings, blood, torture, wounds or dead bodies. If the history was cruel, say it lightly and from a distance, or choose
  another fact.
- Never give instructions somebody could copy to hurt themselves or others.

ALSO
- "title": max 50 characters, 0-1 emoji, promises exactly this story in plain words ("How to Become an Astronaut", "A Day as a
  Roman Soldier"). A number in the title or in scene 1 must appear in the sources as it is.
- "counter": what the little calendar in the corner counts in this story: AGE, YEAR, DAY, HOUR, TIME, STEP or RULE.
- Each scene has "counter": the value at that point ("24", "1912", "6 AM", "3"), true or clearly part of the game (for "you" stories
  a plausible age is fine), never going backwards. YEAR only for calendar years that the sources give; when in doubt use STEP; and "role": 1-2 plain modern English words, what the hero is NOW ("NOBODY", "TRAINEE", "KING").
- "headline": 2-4 words that sum up the scene.
- "punch": "" for every scene. "visual": {{}} for every scene.
- "emphasis": 3-8 single key words copied from the narration.
- "description": 2 sentences on what the video tells. "search_keywords": 3-4 keywords.
- "question": an easy, fun question for the comments that anyone can answer in one word or a name (max 15 words), e.g. "Which step
  would stop you? 👇". Never yes/no.
- "answer": "" unless the question has one right answer that the sources state.
{MOOD_RULE} These stories are mostly "playful".
- "claims": every factual claim of the narration and title (not the jokes).

SOURCES
{source_block}

Return JSON:
{{"title": "...", "category": "explained", "mood": "...", "counter": "...",
 "scenes": [{{"narration": "...", "headline": "...", "counter": "...", "role": "...", "punch": "", "visual": {{}}}}],
 "emphasis": ["..."], "description": "...", "search_keywords": ["..."], "question": "...", "answer": "", "claims": ["..."]}}"""
    raw = punch_up(brain, brain.ask_best(prompt, temperature=0.85), source_block, words, feedback)
    for s in raw.get("scenes", []) if isinstance(raw, dict) else []:
        if isinstance(s, dict):      # odd spaces and hyphens would break captions and voice
            s["narration"] = re.sub(r"[\u00a0\u2000-\u200b\u202f\u2060]+", " ", str(s.get("narration") or "")).replace("\u2011", "-").replace("\u2010", "-")
    script = _normalise_script(raw)
    kept = [s for s in raw.get("scenes", [])[:8] if str(s.get("narration", "")).strip()]
    for sc, src in zip(script["scenes"], kept):
        sc["counter"] = re.sub(r"\s+", " ", str(src.get("counter") or "")).strip()[:8]
        role = str(src.get("role") or "")
        sc["role"] = "" if re.search(r"[^\x00-\x7f]", role) else re.sub(r"[^\w &'/-]", "", role).strip()
        if len(sc["role"]) > 16:
            sc["role"] = next((w for w in sc["role"].split() if 3 < len(w) <= 14), "")
    script["counter"] = re.sub(r"[^A-Za-z ]", "", str(raw.get("counter") or "STEP")).strip().upper()[:8] or "STEP"
    script["category"] = "explained"
    script["format"] = kind or "path"
    if len(script["scenes"]) < 6:
        raise ValueError(f"only {len(script['scenes'])} scenes")
    return script


def punch_up(brain, raw: dict, source_block: str, words: tuple, feedback: str = "") -> dict:
    """A second pair of eyes (Dec 29 2026: first drafts came out dry and 40% too short): right length, better jokes, same facts."""
    scenes = [s for s in (raw.get("scenes") or []) if isinstance(s, dict) and str(s.get("narration") or "").strip()][:8]
    if len(scenes) < 6:
        return raw
    count = lambda texts: sum(len(str(t).split()) for t in texts)
    best = [str(s["narration"]) for s in scenes]
    first = count(best)
    asides = sum(any(len(x.split()) <= 4 for x in re.split(r"(?<=[.!?])\s+", t)) for t in best)
    if words[0] - 6 <= first <= words[1] + 12 and asides >= 5:
        log(f"  the draft has the right length and {asides} asides: kept as it is")      # saves the daily allowance of the strong models
        return raw
    for attempt in range(3):
        short = attempt and count(best) < words[0] - 8
        if attempt and not short:
            break
        res = _rewrite(brain, raw, best, source_block, words, feedback)
        new = [str(x.get("narration") if isinstance(x, dict) else x).strip() for x in res.get("scenes") or []]
        if len(new) == len(best) and all(new) and count(best) - 12 <= count(new) <= words[1] + 25:
            best, raw = new, {**raw, "claims": res.get("claims") or raw.get("claims") or []}
    log(f"  comedy editor: {first} -> {count(best)} words")
    return {**raw, "scenes": [{**s, "narration": t} for s, t in zip(scenes, best)]}


def _rewrite(brain, raw: dict, scenes: list, source_block: str, words: tuple, feedback: str) -> dict:
    draft = "\n".join(f"{i + 1}. ({len(s.split())} words{', TOO SHORT' if i and len(s.split()) < 16 else ''}) {s}" for i, s in enumerate(scenes))
    prompt = f"""You are the comedy editor of a cartoon channel. Here is the first draft of the narration of a 50-second animated story called
"{raw.get('title')}". It has {sum(len(s.split()) for s in scenes)} words: it is too dry and too short. Rewrite it so that a friend would send it to a friend.

DRAFT
{draft}

THIS IS THE TONE (another subject; do not copy its sentences or jokes)
{EXAMPLE}

RULES
- Exactly {len(scenes)} scenes, same order, same events. Scene 1: 10-14 words. Every other scene: 17-21 words. In all {words[0]}-{words[1]} words: count them.
- Talk to one person, out loud: short sentences (3-10 words), contractions, present tense. Cut names, dates and technical words that nobody needs.
- At least 5 scenes end with, or contain, a dry aside of 1-6 words that reacts to the absurd fact just told ("Yes. Math.", "Nobody checks.", "Rude.",
  "Great for your hair. Less great for your head."). Each aside is different, comes out of this very story, and is understood at once.
- To make a scene longer add a concrete, picturable detail from the sources, never filler and never a repetition.
- The last scene ends on the best joke of all, in its final 3-6 words: a true detail that makes the whole effort look silly, or a call-back to the beginning.
- Leave out blood, beheadings and torture, and anything that comes from a legend, a poem or a novel.
- Every fact stays exactly as certain as in the sources: no new numbers, reasons, feelings of real people or events that are not in them. No jokes about
  death, victims, bodies, religions or peoples. No "but wait", "imagine", "you won't believe", "fun fact", em dashes or emojis.
{"- These problems were found in an earlier version, do not bring them back:" + chr(10) + feedback if feedback else ""}

SOURCES
{source_block[:14000]}

Return JSON: {{"scenes": ["<narration of scene 1>", "..."], "claims": ["<every factual claim now in the text>"]}}"""
    try:
        return brain.ask_best(prompt, temperature=0.9)
    except Exception as exc:
        log(f"  comedy editor skipped: {str(exc)[:120]}")
        return {}


CHECK_NOTE = """
7. This is a comic cartoon story. NOT claims of ours, never list them as impressions and never reject them: obvious jokes and asides,
   the premise that "you" are the hero, the hero's feelings, and the hero's illustrative age or hour, and the
   thought experiment of a "what happens if you..." story (it does not claim that anybody can really go there or survive it). But anything a viewer would
   take home as a fact (numbers, requirements, order of events, who did what, "NASA picked ten") must be in the sources.
   Reject it if any real person's death, accident, injury or illness is told with a joke next to it, or at all when the story works without it.
   Reject it if the English is clumsy or wrong (missing words, broken sentences, telegram style): it will be read aloud by a native speaker.
   Reject events from a legend, poem, novel or film told as if they had happened, and anything gory.
   Reject a joke that could be mistaken for a fact, or that laughs at victims, a religion, a people or an illness."""


GRIM = re.compile(r"\b(ashes|buried|funeral|grave|injur\w+|wounded|crash(es|ed)? (head|into)|car crash|plane crash|cancer|disease|suicide|murder\w*|execut(ed|ion\w*)|"
                  r"behead\w*|tortur\w*|slave\w*|massacre\w*|genocide|corpse\w*|blood\w*|bleed\w*|rape\w*|lynch\w*|holocaust|nazi\w*)\b", re.I)
DEATH = re.compile(r"\b(died|dies|dead|death|killed|kills)\b", re.I)


def bad_taste(script: dict) -> list:
    """Words that do not belong in a funny cartoon (Dec 29 2026: a draft joked about a real geologist's fatal accident)."""
    text = " ".join([script.get("title", "")] + [s["narration"] for s in script["scenes"]])
    found = {m.group(0).lower() for m in GRIM.finditer(text)}
    if script.get("format") != "survive":
        found |= {m.group(0).lower() for m in DEATH.finditer(text)}
    return sorted(found)


def tidy(script: dict) -> dict:
    """The counter never goes backwards by mistake and is always there."""
    last = ""
    for i, sc in enumerate(script["scenes"]):
        v = sc.get("counter") or last or str(i + 1)
        a, b = re.fullmatch(r"\d+", v), re.fullmatch(r"\d+", last or "")
        if a and b and int(v) < int(last) and script.get("counter") != "TIME":
            v = last
        sc["counter"] = last = v
    log("  counter: " + script.get("counter", "") + " " + " > ".join(f"{s['counter']}/{s.get('role') or '-'}" for s in script["scenes"]))
    return script
