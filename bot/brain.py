"""Agents 2-4 – editor, writer and fact-checker, powered by the free Gemini API."""
import datetime as dt
import json
import re
import time

from . import polish
from .util import env, log

CATEGORIES = ["science", "space", "tech", "world", "business", "health", "nature", "weird", "culture", "education", "explained"]
# The feeling of a story: sets the narrator's tone (bot/voice.py) and the background music (bot/assemble.py).
MOODS = ["mystery", "tension", "dramatic", "epic", "wonder", "uplifting", "tech", "somber", "playful"]
MOOD_RULE = f"""- "mood": the feeling of the story, one of {MOODS}. It sets the narrator's tone and the music. Prefer
  "mystery" or "tension" when the story has an open question, a secret, a surprise or danger; "somber" for deaths,
  disasters and victims (never "playful" or "epic" there); "wonder" for discoveries and nature; "tech" for
  technology; "uplifting" only for clearly good news."""

# Storytelling rhythm modelled on a viral faceless reel the channel owner chose as the reference (Dec 2026):
# hook -> twist on a black screen -> promise -> one fact per short sentence -> re-hook -> payoff that loops.
STORY_STYLE = """STYLE (the rhythm of the best viral faceless reels; follow it in every scene)
- Sound like a sharp storyteller talking to ONE friend, not a news anchor: plain spoken English, sentences of
  5-12 words, one idea per sentence, active verbs, no jargon, no filler, no greeting, no slow intro.
- Scene 2 OPENS with a short TWIST that flips the hook (max 8 words, starting with "Yet", "But" or "And still"),
  then a short promise line such as "Here's why." or "Here's what really happened." The twist must be TRUE and
  supported by the facts; if the facts give no real contrast, use a neutral open loop instead, e.g. "But that's
  only half the story." Copy the twist sentence word for word into scene 2's "punch".
- In the middle, once: a question the viewer is thinking, answered at once ("Why does that matter? Because ...").
  Once: a short line, made ONLY for this story, that makes the viewer want the best fact (it names the next surprise
  without giving it away, e.g. "Then someone measured the ground."). Speak to the viewer as "you" where it fits.
- NEVER use stock phrases that would fit any video: "that's not even the strangest part", "the real twist comes next",
  "but wait", "you won't believe", "it gets weirder". Half of our past videos had the same one and sounded machine-made.
- DELIVER THE TITLE: the narration must answer exactly what the title asks or promises, with the reason said plainly.
  Never say the same fact twice in other words.
- "punch" (2 or 3 scenes, never scene 1, "" for the others): an exact phrase of 2-7 words copied from that
  scene's narration, its hardest-hitting words (the twist, a number, a verdict). It flashes one word at a time
  on a plain black or white screen, so it must hit hard on its own.
- "emphasis": 3-8 single key words copied from the narration (numbers, names, the strongest nouns and verbs);
  they are coloured in the captions.
"""


class Brain:
    def __init__(self, cfg: dict):
        from google import genai
        self.genai = genai
        # an answer that takes more than 3 minutes rarely comes: ask somebody else
        self.client = genai.Client(api_key=env("GEMINI_API_KEY"), http_options=genai.types.HttpOptions(timeout=180_000))
        self.models = list(cfg.get("gemini_models") or ["gemini-flash-latest"])
        self.cfg = cfg
        self._working_model = None
        self._exhausted = set()   # Gemini models with no allowance left in this run
        self._gemini_down = False
        self._cloudflare_down = False
        self._slow = {}           # how often a model did not answer in time
        self._daily_out = set()   # Gemini models whose daily allowance is used up (busy ones get another chance)

    # ------------------------------------------------------------------ core
    def _fallback_models(self) -> list:
        found = []
        try:
            for m in self.client.models.list():
                name = m.name.replace("models/", "")
                actions = getattr(m, "supported_actions", None) or []
                if "flash" in name and "generateContent" in actions and "image" not in name and "tts" not in name:
                    found.append(name)
        except Exception as exc:
            log(f"  could not list models: {exc}")
        def rank(name):
            nums = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)", name)[:1]] or [0.0]
            return (-nums[0], "lite" in name, "preview" in name)
        return sorted(found, key=rank)

    def ask(self, prompt: str, temperature: float = 0.7, prefer: list | None = None) -> dict:
        """Send a prompt, get JSON back.
        Gemini first (several free models, each with its own daily allowance). A model whose daily
        allowance is used up is skipped at once for the rest of the run. If no Gemini model answers,
        the same prompt goes to Cloudflare Workers AI (free daily allowance on the account we already use
        for pictures), so a Short is never lost just because Gemini is full or overloaded."""
        import os
        forced = os.environ.get("LLM_FORCE", "").lower()
        if forced == "cloudflare":
            return self._ask_cloudflare(prompt, temperature)
        if not self._gemini_down and not self._cloudflare_down:
            try:
                return self._ask_gemini(prompt, temperature, prefer)
            except Exception as exc:
                log(f"  Gemini not available ({str(exc)[:160]}); using Cloudflare AI instead")
                self._gemini_down = True
        if not self._cloudflare_down:
            try:
                return self._ask_cloudflare(prompt, temperature)
            except Exception as exc:
                if "429" in str(exc) or "neurons" in str(exc):
                    self._cloudflare_down = True   # daily allowance used up: don't wait on it again this run
                log(f"  Cloudflare AI not available ({str(exc)[:120]})")
        # Last chance: Gemini again, with much more patience (busy spells usually pass within minutes).
        log("  last chance: trying Gemini again with more patience")
        self._exhausted = set(self._daily_out)
        return self._ask_gemini(prompt, temperature, prefer, patience=900, slow=True)

    def ask_best(self, prompt: str, temperature: float = 0.7) -> dict:
        """For the work that needs talent (writing, jokes, directing): the strongest free models first, each has its own
        daily allowance; then the usual ones."""
        import os
        if os.environ.get("LLM_FORCE", "").lower() != "cloudflare":
            res = self._prefer(prompt, temperature, self.cfg.get("writer_models"))
            if res is not None:
                return res
        return self.ask(prompt, temperature)

    def _prefer(self, prompt: str, temperature: float, models: list | None) -> dict | None:
        """The answer of the first of these models that works now, or None."""
        from google.genai import types
        cfg = types.GenerateContentConfig(temperature=temperature, response_mime_type="application/json", max_output_tokens=32000)
        for model in models or []:
            for attempt in range(2):
                if model in self._daily_out:
                    break
                try:
                    resp = self.client.models.generate_content(model=model, contents=prompt, config=cfg)
                    time.sleep(float(self.cfg.get("gemini_pause_seconds", 2)))
                    data = _parse_json(resp.text)
                    log(f"  (answered by {model})")
                    return data
                except Exception as exc:
                    msg = str(exc)
                    if any(x in msg for x in ("PerDay", "404", "NOT_FOUND", "limit: 0")) or "per day" in msg.lower():
                        self._daily_out.add(model)       # gone for today: don't ask it again in this run
                        self._exhausted.add(model)
                    log(f"  {model} not usable now ({msg[:70]})")
                    if re.search(r"time.?out|timed out|DEADLINE|504", msg, re.I):   # slow today: one more chance later, then no more
                        self._slow[model] = self._slow.get(model, 0) + 1
                        if self._slow[model] >= 2:
                            self._daily_out.add(model)
                        break
                    if model not in self._daily_out and attempt == 0:
                        time.sleep(8)
        return None

    def _ask_gemini(self, prompt: str, temperature: float, prefer: list | None = None,
                    patience: int = 300, slow: bool = False) -> dict:
        from google.genai import types
        cfg = types.GenerateContentConfig(temperature=temperature, response_mime_type="application/json")
        started = time.time()
        if prefer:
            res = self._prefer(prompt, temperature, prefer)
            if res is not None:
                return res
        candidates = ([self._working_model] if self._working_model else []) + self.models
        last_error = None
        for round_ in range(2):
            for model in candidates:
                if not model or model in self._exhausted:
                    continue
                for attempt in range(3):
                    if time.time() - started > patience:  # never block a run for long: fall back instead
                        raise RuntimeError(f"Gemini too slow right now ({last_error})")
                    try:
                        resp = self.client.models.generate_content(model=model, contents=prompt, config=cfg)
                        self._working_model = model
                        time.sleep(float(self.cfg.get("gemini_pause_seconds", 2)))  # stay under per-minute limits
                        return _parse_json(resp.text)
                    except Exception as exc:
                        last_error = exc
                        msg = str(exc)
                        if "404" in msg or "NOT_FOUND" in msg or "not found" in msg.lower():
                            self._exhausted.add(model)
                            self._daily_out.add(model)
                            break
                        if "PerDay" in msg or "per day" in msg.lower() or "limit: 0" in msg:
                            log(f"  {model}: daily free allowance used up, skipping it")
                            self._exhausted.add(model)
                            self._daily_out.add(model)
                            break
                        wait = (40 if slow else 15) * (attempt + 1)
                        log(f"  {model} busy ({msg[:60]}), waiting {wait}s")
                        time.sleep(wait)
                if model != self._working_model:
                    self._exhausted.add(model)
            if round_ == 0:
                candidates = [m for m in self._fallback_models() if m not in self._exhausted]
                log(f"  other Gemini models: {candidates[:5]}")
        raise RuntimeError(f"Gemini did not answer: {last_error}")

    def _ask_cloudflare(self, prompt: str, temperature: float) -> dict:
        import os
        import requests
        from .media import _clean_secret
        account = _clean_secret(os.environ.get("CF_ACCOUNT_ID", ""))
        token = _clean_secret(os.environ.get("CF_API_TOKEN", ""))
        if not account or not token:
            raise RuntimeError("Gemini is not available and Cloudflare AI is not set up")
        url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions"
        last = None
        for model in self.cfg.get("cloudflare_models") or ["@cf/openai/gpt-oss-120b", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"]:
            for attempt in range(2):
                try:
                    r = requests.post(url, timeout=180, headers={"Authorization": f"Bearer {token}"}, json={
                        "model": model, "temperature": temperature, "max_tokens": 12000 if len(prompt) > 6000 else 4000,
                        "messages": [{"role": "system", "content": "You answer with one valid JSON object only, no other text."},
                                     {"role": "user", "content": prompt}]})
                    if not r.ok:
                        raise RuntimeError(f"{r.status_code} {r.text[:200]}")
                    content = r.json()["choices"][0]["message"].get("content") or ""
                    data = _parse_json(content)
                    log(f"  (answered by Cloudflare {model.split('/')[-1]})")
                    return data
                except Exception as exc:
                    last = exc
                    log(f"  Cloudflare {model.split('/')[-1]} failed: {str(exc)[:120]}")
                    time.sleep(5)
        raise RuntimeError(f"No AI model answered (Gemini full, Cloudflare: {last})")

    # ---------------------------------------------------------------- agents
    @staticmethod
    def _playbook() -> str:
        from .learn import playbook_text
        text = playbook_text()
        if not text:
            return ""
        return ("WHAT HAS WORKED ON OUR CHANNEL (from our own numbers; follow it when it fits, but never at the\n"
                "expense of truth, neutrality or the other rules):\n" + text + "\n\n")

    @staticmethod
    def _worked(history: list) -> str:
        """Our most and least watched videos, so the AI leans towards what our audience actually watches."""
        from .learn import top_examples
        ex = top_examples(history)
        return (f"WHAT WORKS ON OUR CHANNEL (views 2 days after publishing):\n{ex}\nPrefer stories of the kind our "
                "audience watched most and avoid the kind they ignored (x normal = compared with the videos published around the same days).\n\n" if ex else "")

    def pick_stories(self, stories: list, history: list, trends: list | None = None) -> list:
        listing = "\n".join(
            f"[{s['id']}] ({s['source']}, reported by {s.get('outlets', 1)} outlets) {s['title']} — {s['summary'][:220]}"
            for s in stories[:150]
        )
        done = "\n".join(f"- {h['title']}" for h in history[-40:]) or "- (none yet)"
        avoid = "; ".join(self.cfg.get("avoid_topics", []))
        prompt = f"""You are the editor of a YouTube Shorts channel that turns real news into 45-second animated explainers
for an international English-speaking audience. Your goal: stories that make people stop scrolling and say "wait, what?".

THE STRANGER TEST: would someone who never follows the news, anywhere in the world, get it in two seconds and want
to know the ending? The story needs something you can SEE (an animal, a person doing something odd, a place, an object,
a record) and a plain human surprise.
BEST: animals, people in extraordinary situations, strange rules and bans, odd events in a country, records,
space with people in it, famous objects and places, sport oddities, nature. Prefer stories reported by 2+ outlets.
WEAK ON OUR CHANNEL (at most ONE of the 6, and only if it is truly spectacular): AI companies and models, chips,
software, cybersecurity, company results, surveys and studies without something to see.
NEVER PICK: {avoid}. Also avoid tragedies, anything graphic, and anything that would be unfair to a private person.
Do not pick a story we already covered:
{done}

{self._worked(history)}{self._playbook()}What people are searching for on Google right now (prefer stories that match these, if they fit the rules):
{", ".join((trends or [])[:30]) or "(not available)"}

Today's stories:
{listing}

Return JSON: {{"picks": [{{"id": <number>, "why": "<one short sentence>",
  "query": "<2-4 words someone would type on YouTube to find videos about this story, e.g. 'mercury probe bepicolombo'>"}}]}}
with the 6 best stories, best first."""
        result = self.ask(prompt, temperature=0.4)
        by_id = {s["id"]: s for s in stories}
        picks = []
        for p in result.get("picks", []):
            try:
                story = by_id.get(int(str(p.get("id")).strip("[] ")))
            except (TypeError, ValueError):
                continue
            if story and story not in picks:
                story["yt_query"] = str(p.get("query") or "").strip() or story["title"]
                story["why"] = str(p.get("why") or "")
                picks.append(story)
        return picks

    def sharpen(self, script: dict, query: str = "", headline: str = "") -> dict:
        """Title and hook contest: several candidates, scored on fixed criteria; the best one wins."""
        first = script["scenes"][0]["narration"]
        last = script["scenes"][-1]["narration"]
        claims = "\n".join(f"- {c}" for c in script.get("claims", [])) or "- (see narration)"
        narration = "\n".join(f"- {sc['narration']}" for sc in script["scenes"])
        prompt = f"""You optimise YouTube Shorts for news. Viewers decide in under 2 seconds whether to keep watching,
from the TITLE in the feed and the FIRST SENTENCE they hear.

The news outlet's own headline (our title must NEVER claim more than this): {headline or "(unknown)"}
Current title: {script['title']}
Current first sentence (hook): {first}
Last sentence (the Short loops back to the hook, so the hook must still follow naturally from it): {last}
What people search on YouTube for this topic: {query or "(unknown)"}
Full narration:
{narration}
Facts you may use (nothing else):
{claims}

1. Write 5 NEW title candidates (max 50 characters, 0-1 emoji, include the search keyword when natural).
2. Write 3 NEW hook candidates (max 14 words, the most surprising fact or number first). The strongest hooks hold
   a contrast or stakes the viewer feels at once (huge vs tiny, expected vs real, "you" affected), in plain words.
TRUTH COMES FIRST: keep exactly who did what and how certain it is. Never turn "helped" into "solved", "may" into
"will", "claims" into "proved", an attempt or a partial result into a success, or a related problem into a famous one
(e.g. progress on a question linked to the Riemann hypothesis is NOT "solved the Riemann hypothesis").
3. Score every candidate, including the current title and current hook, from 0 to 10 on:
   curiosity (makes you need to know more), clarity (understood instantly, no jargon),
   keyword (uses words people search), truth (fully supported by the facts above; anything unsupported or
   exaggerated = 0 and the candidate is out).
Return JSON:
{{"titles": [{{"text": "...", "curiosity": 0, "clarity": 0, "keyword": 0, "truth": 0}}],
 "hooks": [{{"text": "...", "curiosity": 0, "clarity": 0, "keyword": 0, "truth": 0}}]}}"""
        try:
            result = self.ask(prompt, temperature=0.9)
        except Exception as exc:
            log(f"  title contest skipped: {exc}")
            return script

        def best(items, current, max_len, max_words, spoken=False):
            scored = []
            for it in items or []:
                text = str(it.get("text", "")).strip().strip('"')
                try:
                    truth = float(it.get("truth", 0))
                    total = float(it.get("curiosity", 0)) * 1.5 + float(it.get("clarity", 0)) + float(it.get("keyword", 0)) * 0.5
                except (TypeError, ValueError):
                    continue
                if not text or truth < 9 or len(text) > max_len or len(text.split()) > max_words:
                    continue
                if spoken:
                    # second opinion on the opening line: rules for hooks that hold attention (length, a concrete
                    # detail, tension, payoff up front); a "dealbreaker" (greeting, preamble...) is out
                    hs = polish.hook_score(text)
                    if hs["flags"]:
                        continue
                    total += hs["score"] / 100 * 4
                scored.append((round(total, 2), text))
            scored.sort(reverse=True)
            return (scored[0][1] if scored else current), scored[:6]

        title, t_scores = best(result.get("titles"), script["title"], 60, 12)
        hook, h_scores = best(result.get("hooks"), first, 120, 16, spoken=True)
        script = dict(script)
        script["scenes"] = [dict(sc) for sc in script["scenes"]]
        script["title"] = title
        script["scenes"][0]["narration"] = hook
        script["contest"] = {"titles": t_scores, "hooks": h_scores}
        log(f"  title: {title}\n  hook: {hook}")
        return script

    def write_script(self, story: dict, sources: list, feedback: str = "") -> dict:
        source_block = "\n\n".join(f"SOURCE {i+1} ({s['source']}): {s['title']}\n{s['text']}" for i, s in enumerate(sources))
        fix = f"\nA fact-checker rejected your previous draft. Fix these problems:\n{feedback}\n" if feedback else ""
        prompt = f"""Write a YouTube Short (cinematic animated news explainer) about this news story.
Use ONLY facts stated in the sources below. Never invent numbers, quotes, names or dates. If sources disagree, use the
cautious version. Neutral tone, no opinions on politics. Write in English, simple words, short punchy sentences.
{fix}{self._playbook()}
RULES
- 5 scenes. Total narration 52-65 words (about 20 seconds): on our channel Shorts under 22 seconds are watched
  to 71% on average and get the most views; 35+ seconds only 37%.
- Scene 1 is the hook and must make people stop scrolling in under 2 seconds: start with the most surprising
  fact or number of the story itself (the payoff first, not a setup), max 14 words, true to the story. If the
  facts hold a striking contrast (huge vs tiny, expected vs real), put it in the hook.
- Apart from the twist and the promise line, every sentence adds a new fact. No "in today's video".
{STORY_STYLE}
- The last sentence must lead naturally back to the first one, so the Short loops seamlessly when it restarts. That sentence must make full sense on its own and state a real fact: never mention a loop, a cycle or 'back to the start'.
  Do NOT end with "follow", "subscribe" or any call to action.
- "headline": 2 to 5 words shown big on screen (uppercase-friendly), different from the narration.
- "visual" for each scene (what the viewer SEES behind the text):
    {{"kind": "media",
     "footage": "<2-4 word stock VIDEO search in English, concrete and filmable, e.g. 'telescope night sky', 'container ship ocean', 'city traffic timelapse'>",
     "footage2": "<a DIFFERENT 2-4 word stock video search for a second shot of the same moment (another angle or a close-up)>",
     "subject": "<the exact thing to show, named as an encyclopedia would, for the free Wikimedia Commons archive, e.g.
                 'Bengal tiger', 'Periyar Tiger Reserve', 'Lockheed Martin F-35 Lightning II', 'New York Stock Exchange'
                 (a place, animal, object, building or event; never a living person)>",
     "ai_prompt": "<one vivid sentence describing a beautiful cinematic image of this moment; no real people's faces, no logos, no text>",
     "nasa": "<only for space/astronomy stories: 2-4 word NASA image search, e.g. 'Chandra galaxy', else empty>"}}
    or for 1-2 scenes with a striking number from the sources:
    {{"kind": "stat", "value": "<number only, e.g. 113>", "unit": "<short unit, e.g. days per orbit>",
     "footage": "...", "ai_prompt": "...", "nasa": "..."}}
    or, when WHERE it happened matters (never scene 1), at most 1 scene with an animated map of the place:
    {{"kind": "map", "place": {{"label": "<short place label, e.g. Kerala, India>", "country": "<English country name>",
     "lat": <latitude>, "lon": <longitude>}}}}
  Make every scene look different (different places, scales, colours). The footage of a scene must show what its
  narration is about (the object, the place, the action), like a documentary: the viewer should never wonder why
  that picture is there. Prefer one clear subject over a generic mood shot.
  Footage must never show the WRONG place: if the story is about a specific country or city, either name it in the
  search ("seoul city night") or choose neutral close-ups (hands on phone, exam paper, microphone, documents).
  Use simple, literal, filmable words that a stock video site would tag, not abstract ideas.
- "title": a curiosity "bait" title, max 50 characters (longer titles get cut in the Shorts feed), with the main
  keyword people would search, 0-1 emoji. It must be TRUE to the story (no fake claims, no "you won't believe"),
  for example: "This 'Dead' Star Fooled Astronomers for 15 Years".
- "category": one of {CATEGORIES}.
- "description": 2 sentences summarising the story for the YouTube description.
- "search_keywords": 2-4 short keywords to find similar videos.
- "question": one short open question for the comments that invites viewers to share their view or experience
  about this story (max 15 words). Neutral: never take a side on politics, never mock anyone, no yes/no about
  guilt or tragedy. Example: "Would you trust an AI to check your exam answers?"
{MOOD_RULE}
- "place": where the story happens, {{"label": "<short label>", "country": "<English country name>", "lat": <latitude>,
  "lon": <longitude>}}, or null when there is no single place (e.g. a global tech story).
- "claims": list every factual claim used in the narration and title.

SOURCES
{source_block}

Return JSON:
{{"title": "...", "category": "...", "mood": "...", "place": {{...}} or null,
 "scenes": [{{"narration": "...", "headline": "...", "punch": "...", "visual": {{...}}}}],
 "emphasis": ["..."], "description": "...", "search_keywords": ["..."], "question": "...", "claims": ["..."]}}"""
        script = self.ask(prompt, temperature=0.8)
        return _normalise_script(script)

    def verify(self, script: dict, sources: list, headline: str = "", compare_headline: bool = True, note: str = "") -> dict:
        source_block = "\n\n".join(f"SOURCE {i+1} ({s['source']}): {s['title']}\n{s['text']}" for i, s in enumerate(sources))
        narration = "\n".join(f"- {sc['narration']}" for sc in script["scenes"])
        outlet = headline or (sources[0]["title"] if sources else "")
        if compare_headline:
            intro = f"""You are a strict fact-checker for a news channel. Viewers often see ONLY our title and hear ONLY our
first sentence, so those two must be exactly as true and as certain as the news itself.

THE NEWS OUTLET'S OWN HEADLINE: {outlet}"""
            step3 = """3. Say whether our title claims MORE than the outlet's own headline. Adding a fact or number that IS in the
   article is fine. Only answer true when our title is more certain ("may" -> "will", "claims" -> "proved"),
   bigger (a partial result presented as complete) or about a more famous subject than the headline."""
            extra = ""
        else:
            intro = """You are a strict fact-checker for an explainer channel (how things work, what professionals do).
Viewers often see ONLY our title and hear ONLY our first sentence, so those two must be exactly true.
A statement clearly presented as a MYTH or misconception that the video then corrects is not a claim of ours;
the correction itself must be supported by the sources. Phrases that only announce what the video shows
("here is how it is built") are not claims either: do not list them as impressions."""
            step3 = "3. Answer stronger_than_outlet: false (there is no news headline here)."
            extra = """
6. SAFETY: reject (approved false) if the video works as step-by-step instructions for dangerous work (electricity,
   gas, chemicals, heights, weapons, medicine) or presents a rule of one country as true everywhere."""
        extra += note
        prompt = f"""{intro}
OUR TITLE: {script['title']}
OUR FIRST SENTENCE: {script['scenes'][0]['narration']}
COMMENT QUESTION (must be neutral and must not assume facts that are not in the sources): {script.get('question', '')}
{f"OUR ANSWER TO THAT QUESTION (we reply with it to viewers' guesses): {script['answer']}" + chr(10) if script.get('answer') else ""}HEADLINES ON SCREEN: {[sc['headline'] for sc in script['scenes']]}
NARRATION:
{narration}

{source_block}

Do this:
1. List every impression a viewer would get from OUR TITLE and OUR FIRST SENTENCE alone, in plain words
   (e.g. "the Riemann hypothesis has been solved", "AI did it", "it happened this week").
2. For each impression copy the exact source sentence that proves it, or "" if none does. An impression is
   supported only if a source says the SAME thing with the SAME certainty and the SAME subject: a related problem,
   partial progress, an attempt, a claim or a prediction does NOT support "solved", "proved", "cured", "confirmed".
{step3}
4. Does the narration really answer what OUR TITLE asks or promises, about the same subject? If the title mentions
   something the narration never explains (e.g. "for Christmas" and Christmas never comes up), answer approved false
   and say in problems which part of the title is not delivered.
5. Check the narration, headlines, question and answer: any wrong number, name or date, anything unsupported, misleading,
   one-sided on politics, defamatory or unfair to a real person.{extra}

Return JSON:
{{"impressions": [{{"claim": "...", "evidence": "...", "supported": true}}],
 "stronger_than_outlet": false, "approved": true, "problems": ["..."]}}"""
        result = self.ask(prompt, temperature=0.0, prefer=self.cfg.get("checker_models"))
        if isinstance(result, list):   # some models wrap the answer in a list (crashed the Nov 30 run)
            result = next((r for r in result if isinstance(r, dict)), {})
        if not isinstance(result, dict) or "approved" not in result:
            result = {"approved": False, "problems": ["The checker's answer was incomplete; check again."]}
        problems = [str(p) for p in (result.get("problems") or []) if p]
        impressions = [i for i in (result.get("impressions") or []) if isinstance(i, dict)]
        if note:     # a story told to "you": that the viewer does it is the game, not a claim (numbers in it still count)
            game = re.compile(r"^\W*(you|your|the viewer|viewers|it is possible|this video|the video|there (is|are) (a )?(way|step))", re.I)
            for i in impressions:
                if not i.get("supported") and game.search(str(i.get("claim", ""))) and not re.search(r"\d", str(i.get("claim", ""))):
                    i["game"] = True
            problems = [p for p in problems if not re.search(r"(premise|impossible for a human|viewer (is|can)|physically (impossible|step))", p, re.I)]
        all_text = "\n".join(f"{s['title']}\n{s['text']}" for s in sources)
        weak = [i for i in impressions if not i.get("game")] if note else impressions
        weak = [i for i in weak if not i.get("supported") or not evidence_in(i.get("evidence", ""), all_text)]
        unbacked = numbers_backed(f"{script['title']} {script['scenes'][0]['narration']}",
                                  [i.get("evidence", "") for i in impressions if i not in weak])
        if unbacked:
            problems.append(f"Numbers in the title or first sentence not found in the quoted sources: {unbacked}")
        if not impressions:
            problems.append("The fact-check did not list what the title and first sentence claim.")
        for i in weak:
            problems.append(f"Not supported by the sources: {i.get('claim')}")
        stronger = compare_headline and result.get("stronger_than_outlet") in (True, "true", "True")
        if stronger:
            problems.append(f"The title claims more than the outlet's own headline ('{outlet}').")
        approved = str(result.get("approved")).lower() in {"true", "yes", "1"} or (bool(note) and not problems and bool(impressions))
        ok = approved and not weak and impressions \
            and not unbacked and not stronger
        return {"approved": bool(ok), "problems": problems, "impressions": impressions}

    # ------------------------------------------------------------ weekly show
    def pick_weekly(self, stories: list, count: int, date_range: str) -> list:
        listing = "\n".join(
            f"[{s['id']}] ({s['source']}, {s.get('outlets', 1)} outlets) {s['title']} — {s['summary'][:160]}"
            for s in stories[:320]
        )
        prompt = f"""You are the editor-in-chief of "World in a Shot Weekly", a neutral international news roundup on
YouTube for the week {date_range}. Pick the {count} MOST IMPORTANT stories of the week for a global audience:
politics, conflicts, economy, science, technology, climate, health, culture. Balance regions and topics, never pick two
stories about the same event, prefer stories reported by several outlets. Neutral and factual: no opinions.

Stories of the week:
{listing}

For each pick give where it happened. Return JSON:
{{"picks": [{{"id": <number>, "country": "<English country name, or Global>",
  "place": "<short place label, e.g. Seoul, South Korea>", "lat": <latitude>, "lon": <longitude>}}]}}
Most important story first."""
        result = self.ask(prompt, temperature=0.3)
        by_id = {s["id"]: s for s in stories}
        picks = []
        for p in result.get("picks", []):
            try:
                sid = int(str(p.get("id")).strip("[] "))
                place = {"label": str(p.get("place") or p.get("country") or "World"),
                         "country": str(p.get("country") or "Global"),
                         "lat": float(p.get("lat") or 0), "lon": float(p.get("lon") or 0)}
            except (TypeError, ValueError):
                continue
            if sid in by_id:
                picks.append({**by_id[sid], "place": place})
        return picks

    def write_segment(self, story: dict, sources: list, feedback: str = "") -> dict:
        source_block = "\n\n".join(f"SOURCE {i+1} ({s['source']}): {s['title']}\n{s['text']}" for i, s in enumerate(sources))
        fix = f"\nA fact-checker rejected your previous draft. Fix these problems:\n{feedback}\n" if feedback else ""
        prompt = f"""Write one segment of a neutral weekly world-news show (spoken by a news anchor, English).
Use ONLY facts stated in the sources. Never invent numbers, quotes, names or dates. Neutral, calm, factual tone:
no opinions, no loaded words, attribute claims ("officials said", "according to"). Never describe violence graphically.
{fix}
RULES
- 6 scenes, 165-195 words in total (about one minute). No greeting, no call to action.
- Scene 1 opens the story with where and what happened, in one or two sentences. Its visual is {{"kind": "map"}}.
- Scenes 2-6 explain what happened, the background, the reactions, why it matters and what comes next.
- "headline": 3 to 6 words, neutral (shown on screen).
- "category": one of {CATEGORIES}.
- visuals for scenes 2-6:
    {{"kind": "media", "footage": "<2-4 literal words for a stock VIDEO search. Prefer neutral close-ups that fit any
      country: hands typing, documents, newspaper, microphone, flag, computer screen, satellite, ambulance, ship at sea.
      Never ask for a skyline, street or city view unless you write the exact city name in the search>",
      "ai_prompt": "<one symbolic illustration idea, no real people, no fake scene of the real event>"}}
    or one striking number from the sources: {{"kind": "stat", "value": "<number only>", "unit": "<short unit>",
      "footage": "...", "ai_prompt": "..."}}
- "claims": every factual claim used.

SOURCES
{source_block}

Return JSON: {{"headline": "...", "category": "...", "scenes": [{{"narration": "...", "visual": {{...}}}}],
 "claims": ["..."]}}"""
        seg = self.ask(prompt, temperature=0.6)
        if isinstance(seg, list):  # sometimes the answer is wrapped in a list
            seg = seg[0] if seg and isinstance(seg[0], dict) else {}
        scenes = []
        for i, sc in enumerate((seg.get("scenes") or [])[:7]):
            narration = str(sc.get("narration", "")).strip()
            if not narration:
                continue
            vis = dict(sc.get("visual") or {})
            if i == 0:
                vis = {"kind": "map"}
            elif vis.get("kind") != "stat" or not str(vis.get("value", "")).strip():
                vis["kind"] = "media"
            for key in ("footage", "ai_prompt"):
                vis[key] = str(vis.get(key) or "").strip()
            scenes.append({"narration": narration, "headline": "", "visual": vis})
        if len(scenes) < 3:
            raise ValueError("segment has too few scenes")
        category = str(seg.get("category", "world")).lower()
        return {"title": str(seg.get("headline", "")).strip()[:60], "headline": str(seg.get("headline", "")).strip()[:60],
                "category": category if category in CATEGORIES else "world", "scenes": scenes,
                "claims": seg.get("claims", [])}

    MASCOT = ("a stylized 3D cartoon young engineer with big expressive eyes, short dark curly hair, a bright orange "
              "work jacket and a white hard hat")

    def write_explainer(self, topic: str, sources: list, feedback: str = "") -> dict:
        """A Short for the explainer channel: how something really works / what professionals really do."""
        source_block = "\n\n".join(f"SOURCE {i+1} ({s['source']}): {s['title']}\n{s['text'][:7000]}" for i, s in enumerate(sources))
        fix = f"\nA fact-checker rejected your previous draft. Fix these problems:\n{feedback}\n" if feedback else ""
        MASCOT = self.MASCOT
        prompt = f"""Write a YouTube Short for an English explainer channel about how the world really works.
TOPIC: {topic}
Show what really happens / what professionals really do, with the correct TECHNICAL NAMES, and bust one common
myth or misconception about it. Use ONLY facts stated in the sources below; never invent numbers, names or rules.
If something differs between countries (rules, colours, standards), say so or name the place.
SAFETY: this is not a tutorial. Never give step-by-step instructions for anything dangerous (electricity, gas,
chemicals, heights, weapons, medicine). For risky work say that trained / licensed professionals do it and why.
Write simple words, short punchy sentences, a curious and friendly tone.
{fix}
RULES
- 5 or 6 scenes. Total narration 110-140 words (about 45 seconds).
- Every sentence must be something the sources actually say (simplified, but with the same meaning).
  No vague hype the sources do not state: no "secret tricks", "never fails", "always", "the strongest".
- Scene 1 is the hook (max 14 words): ONE concrete, surprising fact from the sources about the thing as it is
  built or used TODAY, that makes viewers ask "wait, why?" (e.g. "Most brick walls hide a waterproof strip just
  above the ground."). No history trivia as a hook.
- Every sentence must be crystal clear to a 12-year-old on first hearing; if a fact is confusing, leave it out.
- Each middle scene introduces ONE technical term and what it does, in plain words.
- One scene starts with "Myth:" followed by the misconception, then "Reality:" with what the sources say.
  Only bust a myth if the sources contain the facts that correct it.
- The last sentence leads naturally back to the first one (the Short loops). That sentence must make full sense on its own and state a real fact: never mention a loop, a cycle or 'back to the start'. No call to action.
- "headline": the TECHNICAL TERM of that scene (2-4 words, e.g. "DAMP-PROOF COURSE", "RESIDUAL CURRENT DEVICE"),
  or "MYTH" / "REALITY" for the myth scene, or a 2-4 word hook for scene 1.
- "visual" for each scene (the pictures are 3D renders in the style of a high-end "How It's Made" animation):
    {{"kind": "media",
     "ai_prompt": "<one sentence that STARTS with the real object and its real materials, then the view, e.g.
                   'a red clay brick wall with grey mortar joints, cutaway at ground level showing a thin black
                   waterproof layer between two rows of bricks'. Concrete and physically correct: no glowing, neon,
                   glass or sci-fi elements unless the real object has them>",
     "ai_prompt2": "<a DIFFERENT view of the same thing for the second half of the scene: exploded view, extreme
                    close-up, the mechanism in action, or a wider shot>",
     "footage": "<2-3 common words for a stock video as a fallback, naming the object or the worker, e.g. 'brick wall'>",
     "nasa": ""}}
    or for 1 scene with a striking number from the sources:
    {{"kind": "stat", "value": "<number only>", "unit": "<short unit>", "ai_prompt": "...", "ai_prompt2": "",
     "footage": "...", "nasa": ""}}
  Scene 1 picture: a dramatic close-up of the moment of tension (e.g. water creeping up a wall, a spark at a
  loose wire, a gear about to jam) WITH the channel's character: {MASCOT}.
  Last scene picture: the payoff (the finished thing working) with the same character, described with the same words.
  Never put text, labels or numbers in the pictures; no real people, no brands.
- "title": max 50 characters, curiosity but TRUE, with the main search keyword, 0-1 emoji
  (e.g. "Why Walls Have a Hidden Plastic Layer").
- "category": "education".
- "description": 2 sentences: what the video explains.
- "search_keywords": 2-4 keywords.
- "question": one short open question for the comments (max 15 words), e.g. "Did you know walls need this layer?"
- "claims": every factual claim used in the narration and title.

SOURCES
{source_block}

Return JSON:
{{"title": "...", "category": "education", "scenes": [{{"narration": "...", "headline": "...", "visual": {{...}}}}],
 "description": "...", "search_keywords": ["..."], "question": "...", "claims": ["..."]}}"""
        script = _normalise_script(self.ask(prompt, temperature=0.7))
        script["category"] = "education"
        return script

    def explainer_topics(self, done: list, categories: list) -> list:
        """Propose topics (used when Luca's list is empty)."""
        prompt = f"""Propose 8 topics for short English explainer videos about how the world really works
(what professionals really do, how everyday things work, with technical names and one common myth each).
Spread them over these areas: {", ".join(categories)}.
Must be explainable from an encyclopedia article. No dangerous how-to topics (weapons, drugs, hacking, self-harm).
Already done (do not repeat): {"; ".join(done[-60:]) or "(none)"}
Return JSON: {{"topics": [{{"topic": "<e.g. How a brick wall is built>", "wikipedia": "<best English Wikipedia
article title, e.g. Brickwork>", "query": "<2-4 words people type on YouTube>"}}]}}"""
        res = self.ask(prompt, temperature=0.9)
        return [t for t in res.get("topics", []) if isinstance(t, dict) and t.get("topic")]

    def curiosity_topics(self, done: list, themes: list | None = None, avoid_themes: list | None = None,
                         occasions: list | None = None, seasonal_ok: bool = True, rubric: dict | None = None,
                         examples: str = "") -> list:
        """Evergreen curiosities for "World Explained"; during a weekly rubric (football, biology...) only on it."""
        themes = themes or ["geography and borders", "history", "science and nature"]
        focus = (f"THIS WEEK'S RUBRIC: {rubric.get('name')}. Every topic must be about {rubric.get('about')}.\n"
                 if rubric else "")
        if occasions and seasonal_ok:
            season = (f"Today is {dt.date.today():%B} {dt.date.today().day}. Coming up for our viewers: "
                      f"{'; '.join(occasions)}.\nMake 2 of the 10 topics SEASONAL: they explain the history, science or "
                      "origin behind one of these occasions (e.g. why Christmas is on December 25, why the solstice is "
                      "the shortest day), still with facts from one Wikipedia article. Mark them \"seasonal\": true and "
                      "all the others \"seasonal\": false.\n")
        else:
            season = 'Mark every topic "seasonal": false.\n'
        worked = (f"WHAT WORKS ON OUR CHANNEL (views 2 days after publishing):\n{examples}\nPropose topics with the "
                  "qualities of the most watched ones (the kind of question, how everyday or surprising it is) and "
                  "avoid the qualities of the least watched ones.\n" if examples else "")
        prompt = f"""Propose 10 topics for 30-second YouTube Shorts that TEACH a surprising, evergreen fact about how
the world works and WHY it is that way. {focus}Spread them over these themes: {", ".join(themes)}.
{worked}
THE STRANGER TEST: each topic must be about something people have seen or done themselves (a match, a flight, a
meal, their own body, a pet, money, a flag) and must make them think "wait, why IS that?". Obscure species, technical
terms and lab science fail the test.
Prefer a SPECIFIC surprising fact with a concrete hook (a record, an odd rule, an unexpected origin, a striking
number) over broad textbook subjects (how tides work, why the sky is blue) that big channels already cover.
Our viewers are mostly adults in the United States (then India and the UK). List the topics from the MOST to the
least likely to make them stop scrolling and watch to the end.
{"Prefer themes OTHER than these (used in the last videos): " + ", ".join(avoid_themes) + "." if avoid_themes else ""}
Good examples of the style: why China has one time zone, why some houses sit in two countries, why a football
match lasts 90 minutes, why flamingos are pink, why some birds sleep while flying.
Each topic must be explainable from one English Wikipedia article and must NOT be breaking news.
Avoid topics centred on an ongoing war, terrorism, or an ethnic or religious conflict; no medical advice.
{season}Already done (do not repeat, not even reworded): {"; ".join(done[-120:]) or "(none)"}
{self._playbook()}Return JSON: {{"topics": [{{"topic": "<a question, e.g. Why is Kaliningrad part of Russia?>",
 "theme": "<one of the themes above>", "seasonal": <true or false>,
 "wikipedia": "<exact English Wikipedia article title>",
 "query": "<2-4 words people type on YouTube>",
 "place": <null, or when the topic is about a specific place: {{"label": "<short label>", "country": "<English country
           name>", "lat": <latitude>, "lon": <longitude>}}>}}]}}"""
        res = self.ask(prompt, temperature=0.95)
        return [t for t in res.get("topics", []) if isinstance(t, dict) and t.get("topic")]

    def write_curiosity(self, topic: dict, sources: list, feedback: str = "", words: tuple = (125, 140)) -> dict:
        """Short (25-40 s) that teaches the 'why' behind a curiosity about the world."""
        place = topic.get("place") if isinstance(topic.get("place"), dict) and topic["place"].get("country") else {}
        if place:
            map_rule = (f'- Scene 2 visual is a map: {{"kind": "map", "place": {json.dumps(place)}}}\n'
                        "  You may use ONE more map scene later for another place that matters to the story (English "
                        "country name, correct latitude and longitude).")
        else:
            map_rule = ("- Use a map scene ({\"kind\": \"map\", \"place\": {\"label\": \"...\", \"country\": \"<English "
                        "country name>\", \"lat\": 0, \"lon\": 0}}) only if a specific place matters to the story; "
                        "otherwise every scene is a media or stat scene.")
        source_block = "\n\n".join(f"SOURCE {i+1} ({s['source']}): {s['title']}\n{s['text'][:9000]}"
                                    for i, s in enumerate(sources))
        fix = f"\nA fact-checker rejected your previous draft. Fix these problems:\n{feedback}\n" if feedback else ""
        prompt = f"""Write a short YouTube Short (25-40 seconds) for "World Explained", the series of an English channel.
It must TEACH something: the history, geography, law or economics that explains the curiosity, not just state it.
TOPIC: {topic['topic']}
Use ONLY facts stated in the sources below; never invent numbers, dates or names.
Be strictly neutral: if a territory or name is disputed, say who claims what, without taking sides or judging.
{fix}{self._playbook()}
RULES
- {"6 or 7" if words[1] > 110 else "5 or 6"} scenes. Total narration {words[0]}-{words[1]} words (about {round(words[1] / 2.3 / 5) * 5} seconds,
  not more). Simple words, short sentences, fast rhythm: every sentence must add a new fact.
- Scene 1 is the hook (max 14 words): the surprising fact or a question viewers want answered. Never start
  with a date. No later scene may repeat the hook or another scene. Scene 1's visual is never a map: it is the
  most spectacular, eye-catching real view of the subject (its "subject" and "footage" must find a striking shot).
- Then explain step by step WHY (cause -> consequence), with concrete dates, numbers or names from the sources. End with one takeaway sentence that leads naturally back to the first sentence (the Short loops). That sentence must make full sense on its own and state a real fact: never mention a loop, a cycle or 'back to the start'.
{STORY_STYLE}
- "headline" for each scene: 2-4 words in capitals-friendly style (e.g. "A 1945 DECISION", "CUT OFF BY LAND").
  Scene 1's headline is on screen from the very first frame: make it the intriguing question or claim in 2-5
  words (e.g. "ONE TIME ZONE?", "A HOUSE IN 2 COUNTRIES").
{map_rule}
- Other scenes: {{"kind": "media",
   "subject": "<the exact thing to show, named as an encyclopedia would, e.g. '1930 FIFA World Cup', 'Atlantic puffin',
              'Wembley Stadium', 'Harald Bluetooth runestone' (never a living person)>",
   "footage": "<2-3 common words a stock video site has, e.g. 'baltic sea coast', 'old treaty document', 'border crossing'>",
   "footage2": "<a DIFFERENT 2-3 word stock search for a second shot>",
   "ai_prompt": "<one vivid sentence for a cinematic film still that shows exactly this scene's subject (the object,
              place or moment the narration talks about), historically accurate details, atmospheric light; no
              text, no real people's faces, no flags with errors>",
   "nasa": ""}}
  or for 1 scene with a striking number from the sources:
   {{"kind": "stat", "value": "<number only>", "unit": "<short unit>", "footage": "...", "ai_prompt": "...", "nasa": ""}}
- "title": max 50 characters, TRUE, with the main search keyword and 0-1 emoji. A specific, surprising claim or
  question with a concrete detail (a number, a name, a place) that makes people curious, e.g. "Russia Owns a
  Piece of the EU 🇷🇺" or "Why a Football Match Lasts 90 Minutes". Never a textbook heading like "Tidal Locking
  Explained" or "The Origin of the QWERTY Keyboard".
- "category": "explained".
- "description": 2 sentences on what the video explains.
- "search_keywords": 3-4 keywords.
- "question": an EASY comment prompt anyone can answer in a few seconds with one word, a number or a name (max 15
  words), like a quiz or a guess that the video does NOT answer, e.g. "Guess: how many time zones does Russia
  have? 👇", "Which country would you add to this list? 👇" or "Spain or Portugal: which one? 👇". Never an obscure
  year, a Latin name or a technical term nobody can guess, and never a yes/no "Would you...?" question.
- "answer": the correct answer to the question in a few words, stated in the sources (we reply to viewers' guesses
  with it), or "" if the question has no single right answer.
{MOOD_RULE}
- "claims": every factual claim used in the narration and title.

SOURCES
{source_block}

Return JSON:
{{"title": "...", "category": "explained", "mood": "...",
 "scenes": [{{"narration": "...", "headline": "...", "punch": "...", "visual": {{...}}}}],
 "emphasis": ["..."], "description": "...", "search_keywords": ["..."], "question": "...", "answer": "...", "claims": ["..."]}}"""
        raw = self.ask(prompt, temperature=0.7)
        for sc in raw.get("scenes", []) if isinstance(raw, dict) else []:
            vis = sc.get("visual") if isinstance(sc, dict) else None
            if isinstance(vis, dict) and vis.get("kind") == "map" and not isinstance(vis.get("place"), dict) and place:
                vis["place"] = place
        script = _normalise_script(raw)
        script["category"] = "explained"
        return script

    def pick_visuals(self, scenes: list, options: list) -> list:
        """Documentary check (Dec 14 2026): an AI looks at a frame of every candidate picture and keeps, for each
        scene, the ones that really show what the narration says. options[i] is a list of (label, jpeg bytes) for
        scene i (empty for scenes without candidates). Returns, per scene, the indexes of the fitting candidates,
        best first ([] when none fits). One request for the whole video; on any problem the original order is kept."""
        from google.genai import types
        self.last_searches = {}   # scene index -> a better stock search, for scenes where nothing fits
        keep_all = [list(range(len(o))) for o in options]
        parts, lines = [], []
        for i, (sc, opts) in enumerate(zip(scenes, options)):
            if not opts:
                continue
            lines.append(f'SCENE {i + 1}: "{sc["narration"]}" (on screen: {sc.get("headline", "")})')
            for k, (label, jpeg) in enumerate(opts):
                parts.append(types.Part.from_text(text=f"Scene {i + 1}, picture {k + 1} ({label}):"))
                parts.append(types.Part.from_bytes(data=jpeg, mime_type="image/jpeg"))
        if not parts:
            return keep_all
        prompt = ("You are the picture editor of a documentary-style YouTube Short. For each scene below you get "
                  "the narration and a few candidate pictures (stills of stock clips or photos). Keep only the "
                  "pictures that clearly SHOW what the narration of that scene talks about (the object, place, animal, "
                  "action or event), so the viewer immediately understands why they are on screen. Reject pictures of "
                  "the wrong place or country, wrong era, wrong animal or object, unrelated generic people, visible "
                  "logos or watermarks, text-heavy images, and ugly or blurry frames. Order the kept pictures from "
                  "best to worst; for scene 1 the most striking, eye-catching one comes first. Return an empty list "
                  "for a scene when none fits, and then give in \"search\" 2-4 simple English words a stock video "
                  "site would tag, for a clip that WOULD fit (concrete and filmable, e.g. \"veins on wrist closeup\", "
                  "\"blood cells microscope\").\n\n" + "\n".join(lines) + "\n\nReturn JSON: {\"choices\": "
                  "[{\"scene\": <number>, \"keep\": [<picture numbers, best first>], \"why\": \"<5 words>\", "
                  "\"search\": \"<only when keep is empty>\"}]}")
        try:
            data = self._ask_gemini([prompt] + parts, temperature=0.1, patience=150)
            choices = {int(c.get("scene", 0)): c for c in data.get("choices", []) if isinstance(c, dict)}
            out = []
            for i, opts in enumerate(options):
                c = choices.get(i + 1)
                if not opts:
                    out.append([])
                elif c is None:
                    out.append(list(range(len(opts))))
                else:
                    keep = c.get("keep") if isinstance(c.get("keep"), list) else []
                    idx = []
                    for k in keep:
                        try:
                            k = int(k) - 1
                        except (TypeError, ValueError):
                            continue
                        if 0 <= k < len(opts) and k not in idx:
                            idx.append(k)
                    out.append(idx)
                    if not idx and str(c.get("search") or "").strip():
                        self.last_searches[i] = str(c["search"]).strip()[:60]
            log("  picture check: " + "; ".join(
                f"scene {i + 1}: " + (f"kept {[k + 1 for k in out[i]]}" if out[i] else "none fits")
                + f" ({(choices.get(i + 1) or {}).get('why', '')})" for i in range(len(options)) if options[i]))
            return out
        except Exception as exc:
            log(f"  picture check skipped ({str(exc)[:120]})")
            return keep_all

    def choose_hashtags(self, script: dict, candidates: list, trends: list, n: int = 12) -> list:
        prompt = f"""Pick hashtags for this YouTube Short. Title: "{script['title']}". Topic: {script['description']}

Hashtags used right now by the most viewed similar Shorts (with how often they appear):
{candidates[:40]}

Google search trends right now (only use one if it is truly related to the topic):
{trends[:25]}

Choose {n} hashtags, all RELEVANT to this video (misleading hashtags are against YouTube rules):
first the 3 most important (YouTube shows them above the title), then specific ones about the subject (names,
places, the field) and a few broad popular ones that fit (e.g. #didyouknow, #facts, #science, #history).
Format: "#word" with no spaces. Return JSON: {{"hashtags": ["#...", ...]}}"""
        result = self.ask(prompt, temperature=0.3)
        tags = []
        for tag in result.get("hashtags", []):
            tag = "#" + re.sub(r"[^A-Za-z0-9_]", "", str(tag))
            if len(tag) > 2 and tag.lower() not in [t.lower() for t in tags]:
                tags.append(tag)
        return tags[:n]


# ---------------------------------------------------------------------- helpers
def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9%$.,]+", " ", str(text).lower()).split())


def evidence_in(evidence: str, source_text: str) -> bool:
    """True if the quoted evidence really comes from the article (not invented by the checker)."""
    ev, src = _norm(evidence), _norm(source_text)
    if len(ev) < 12:
        return False
    if ev in src:
        return True
    words = ev.split()
    grams = [" ".join(words[i:i + 3]) for i in range(max(1, len(words) - 2))]
    found = sum(1 for g in grams if g in src)
    return found >= 0.85 * len(grams)


def numbers_backed(text: str, evidences: list) -> list:
    """Numbers in our text that appear in none of the (verified) evidence sentences."""
    nums = set(re.findall(r"\d+(?:[.,]\d+)?", str(text)))
    joined = " ".join(_norm(e) for e in evidences)
    return [n for n in nums if n not in joined]


def _parse_json(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        data = json.loads(text)
        if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
            return data[0]
        if isinstance(data, list):
            # some models answer with just the list we asked for inside an object: hand it back under every
            # list key our prompts use (crashed runs on Dec 4 and 5)
            return {key: data for key in ("topics", "picks", "stories", "replies", "hashtags", "items", "scenes")}
        return data
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        try:
            if match:
                return json.loads(match.group(0))
            raise
        except json.JSONDecodeError:
            from json_repair import repair_json      # a missing comma or bracket in a long answer
            data = repair_json(text, return_objects=True)
            if isinstance(data, dict) and data:
                return data
            raise


def _normalise_script(script: dict) -> dict:
    scenes = []
    for sc in script.get("scenes", [])[:8]:
        narration = str(sc.get("narration", "")).strip()
        if not narration:
            continue
        visual = dict(sc.get("visual") or {})
        if visual.get("kind") == "map" and isinstance(visual.get("place"), dict):
            pass  # geography scene (globe turning to the place)
        elif visual.get("kind") != "stat" or not str(visual.get("value", "")).strip():
            visual["kind"] = "media"
        for key in ("footage", "footage2", "ai_prompt", "ai_prompt2", "nasa", "subject"):
            visual[key] = str(visual.get(key) or "").strip()
        punch = str(sc.get("punch") or "").strip().strip('"')
        scenes.append({"narration": narration, "headline": str(sc.get("headline", "")).strip()[:40], "visual": visual,
                       "punch": punch if 2 <= len(punch.split()) <= 8 else ""})
    if len(scenes) < 3:
        raise ValueError("script has too few scenes")
    category = str(script.get("category", "world")).lower()
    mood = str(script.get("mood") or "").strip().lower()
    place = script.get("place") if isinstance(script.get("place"), dict) else None
    if place:
        try:
            place = {"label": str(place.get("label") or place.get("country") or "").strip()[:40],
                     "country": str(place.get("country") or "").strip(),
                     "lat": float(place.get("lat")), "lon": float(place.get("lon"))}
            if not (place["country"] and -90 <= place["lat"] <= 90 and -180 <= place["lon"] <= 180):
                place = None
        except (TypeError, ValueError):
            place = None
    for i, sc in enumerate(scenes):   # a map scene without a usable place (or as the opening) shows footage
        vis = sc["visual"]
        if vis.get("kind") == "map":
            pl = vis.get("place")
            ok = isinstance(pl, dict) and bool(pl.get("country"))
            if ok:
                try:
                    pl["lat"], pl["lon"] = float(pl.get("lat")), float(pl.get("lon"))
                except (TypeError, ValueError):
                    ok = False
            if i == 0 or not ok:
                vis["kind"] = "media"
                vis["footage"] = vis.get("footage") or sc["headline"].lower()
    return {
        "mood": mood if mood in MOODS else "",
        "place": place,
        "title": str(script.get("title", "")).strip()[:95] or scenes[0]["headline"],
        "category": category if category in CATEGORIES else "world",
        "scenes": scenes,
        "description": str(script.get("description", "")).strip(),
        "search_keywords": [str(k) for k in script.get("search_keywords", [])][:4],
        "question": str(script.get("question", "")).strip()[:140],
        "answer": str(script.get("answer") or "").strip()[:120],
        "claims": script.get("claims", []),
        "emphasis": [str(w).strip() for w in (script.get("emphasis") or []) if str(w).strip()][:8],
    }
