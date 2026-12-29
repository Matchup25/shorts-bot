"""World Explained: one Short a day (US evening) that teaches an evergreen curiosity, next to the three news
Shorts. Each week has a rubric (football, biology, space... see config.yaml -> curiosity.rubrics); weeks without
one mix themes (odd borders, time zones, history...) with seasonal topics before holidays (bot/occasions.py).

Same channel and the same safeguards as the news Shorts: facts only from encyclopedia articles (research.py),
strict fact-check, neutral wording; plus a globe that turns to the place. Also posted as an Instagram Reel.
Settings: config.yaml -> curiosity. Optional list of topics to do first: curiosity_topics.txt (one per line).

  python -m bot.curiosity --check   (is a video due? writes due=true/false)
  python -m bot.curiosity           (DRY_RUN=true: make the video but do not upload)
"""
import datetime as dt
import json
import os
import re
import sys

from . import slots
from .util import DATA, OUTPUT, ROOT, load_config, log

HISTORY = DATA / "curiosity_history.json"
TOPICS = ROOT / "curiosity_topics.txt"


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def _overlap(a: str, b: str) -> float:
    """Share of words two sentences have in common (0-1)."""
    wa, wb = set(_norm(a).split()), set(_norm(b).split())
    return len(wa & wb) / max(1, min(len(wa), len(wb)))


def load_history() -> list:
    return json.loads(HISTORY.read_text()) if HISTORY.exists() else []


def _news() -> list:
    """The news Shorts (until Dec 29 2026) used the same times: a slot they filled is taken."""
    from .util import load_history as news_history
    return news_history()


def rubric_for(cfg: dict, when: dt.datetime | str | None = None) -> dict | None:
    """The weekly rubric (football, biology...) of the week (Monday-Sunday, Zurich time) a video goes live in."""
    from zoneinfo import ZoneInfo
    cur = cfg.get("curiosity") or {}
    rubrics, plan, start = cur.get("rubrics") or {}, cur.get("rubrics_plan") or [], cur.get("rubrics_start")
    if not (rubrics and plan and start):
        return None
    if isinstance(when, str):
        when = dt.datetime.fromisoformat(when.replace("Z", "+00:00"))
    when = when or dt.datetime.now(dt.timezone.utc)
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.timezone.utc)
    day = when.astimezone(ZoneInfo(cfg.get("timezone") or "Europe/Zurich")).date()
    first = dt.date.fromisoformat(start)
    week = (day - first).days // 7
    if week < 0:
        return None
    if week < len(plan):
        key = plan[week]
    else:  # after the plan: the rubrics that may come back, in turn
        cycle = [k for k in plan if (rubrics.get(k) or {}).get("repeat", True)]
        if not cycle:
            return None
        key = cycle[(week - len(plan)) % len(cycle)]
    if key not in rubrics:
        return None
    return {**rubrics[key], "key": key, "week": (first + dt.timedelta(weeks=week)).isoformat()}


def _slot_cfg(cfg: dict) -> dict:
    cur = cfg.get("curiosity") or {}
    return {**cfg, "publish_times": cur.get("publish_times") or [],
            "timezone": cur.get("timezone") or cfg.get("timezone", "Europe/Zurich")}


def length_variant(cfg: dict, history: list) -> tuple[str, dict]:
    """Length test: alternate ~60 s and ~40 s videos (config curiosity.lengths)."""
    lengths = (cfg.get("curiosity") or {}).get("lengths") or {}
    if not lengths:
        return "long", {"words": [125, 140], "min": 115, "max": 150}
    names = sorted(lengths)                       # ["long", "short"]
    made = [h for h in history if h.get("video_id")]
    name = names[len(made) % len(names)]
    return name, lengths[name]


def summary(md: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(md + "\n")


def due_check() -> None:
    cfg = load_config()
    test = os.environ.get("DRY_RUN", "").lower() == "true"
    cur = cfg.get("curiosity") or {}
    enabled = cur.get("enabled", True) and dt.date.today().isoformat() >= str(cur.get("start_date", "2000-01-01"))
    slot_cfg = _slot_cfg(cfg)
    due = test or (enabled and slots.uses_slots(slot_cfg)
                   and bool(slots.choose(slot_cfg, load_history() + _news(), slots.is_manual())[0]))
    log(f"World Explained video due: {due}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as fh:
            fh.write(f"due={'true' if due else 'false'}\n")


def listed_topics() -> list:
    if not TOPICS.exists():
        return []
    return [ln.strip() for ln in TOPICS.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")]


def cartoon_style() -> bool:
    """Cartoon stories (config: style) are the only kind of Short since Dec 29 2026."""
    return str(load_config().get("style", "cartoon")).lower() == "cartoon"


def candidates(brain, history: list, yt, rubric: dict | None = None, refused: list | None = None) -> list:
    """Topics to try, best first: the list file in order, otherwise proposals ranked by the AI."""
    from . import youtube
    done = {_norm(h["topic"]) for h in history}
    mine = [{"topic": t, "wikipedia": "", "query": t} for t in listed_topics() if _norm(t) not in done]
    if mine and not rubric:
        return mine[:3]
    from . import occasions
    cur = load_config().get("curiosity") or {}
    recent_themes = [h.get("theme") for h in history[-3:] if h.get("theme")]
    # seasonal topics (Christmas, solstice...): only in weeks without a rubric, about one a day
    seasonal_ok = (not rubric and cur.get("seasonal", True)
                   and not any(h.get("seasonal") for h in history[-1:]))
    themes = (rubric or {}).get("themes") or cur.get("themes")
    from .learn import top_examples
    from . import story
    if cartoon_style():
        saved = story.bank_take((rubric or {}).get("key") or "", done)
        if saved and not refused:
            log(f"  {len(saved)} ideas left from earlier: " + "; ".join(t["topic"] for t in saved[:4]))
            return saved[:4]
        found = story.topics(brain, [h["topic"] for h in history], rubric, occasions.upcoming(), seasonal_ok, top_examples(history),
                             [h["format"] for h in history[-3:] if h.get("format")], refused)
    else:
        found = brain.curiosity_topics([h["topic"] for h in history], themes, recent_themes, occasions.upcoming(), seasonal_ok, rubric,
                                       top_examples(history))
    ideas = [t for t in found if _norm(t["topic"]) not in done]
    for t in ideas:
        t["seasonal"] = seasonal_ok and str(t.get("seasonal")).lower() in {"true", "1", "yes"}
    for i, t in enumerate(ideas):
        t["ai_rank"] = i                     # the AI lists them from most to least fascinating
    if yt:
        for t in ideas:
            d = youtube.shorts_demand(yt, t.get("query") or t["topic"], hours=24 * 90)
            t["demand"] = d["views"] if d else 0
        by_demand = sorted(ideas, key=lambda t: t.get("demand", 0), reverse=True)
        for i, t in enumerate(by_demand):
            t["demand_rank"] = i
        # a week of data showed no link between YouTube search interest and our views: it only breaks ties
        ideas.sort(key=lambda t: t["ai_rank"] + 0.3 * t.get("demand_rank", 0))
        for t in ideas:
            log(f"    #{t['ai_rank'] + 1:<2} {t.get('demand', 0):>10} views  [{t.get('theme', '?')}]"
                f"{' (seasonal)' if t.get('seasonal') else ''} {t['topic']}")
    if cartoon_style():
        story.bank_keep((rubric or {}).get("key") or "", ideas)
        return ideas[:4]
    # variety: a theme used in the last two videos goes after the others (YouTube dislikes repetitive channels)
    last2 = {h.get("theme") for h in history[-2:] if h.get("theme")}
    ideas.sort(key=lambda t: t.get("theme") in last2)
    return ideas[:4]


def main() -> None:
    from . import assemble, cartoon, instagram, story, media, polish, render, research, voice, youtube
    from .brain import Brain
    from .main import pick_voice

    cfg = load_config()
    cur = cfg.get("curiosity") or {}
    dry_run = os.environ.get("DRY_RUN", "").lower() == "true"
    history = load_history()
    OUTPUT.mkdir(exist_ok=True)
    slot, publish_slot = None, None
    if slots.uses_slots(_slot_cfg(cfg)):
        slot, publish_slot = slots.choose(_slot_cfg(cfg), history + _news(), slots.is_manual())
        if not slot:
            log("No World Explained video is due right now.")
            return
        log(f"Making the World Explained video for slot {slot} UTC")

    brain = Brain(cfg)
    yt = youtube.service()
    # learn from the results (views, watch time) of the videos so far
    try:
        from . import learn
        from .util import load_history as load_news_history
        learn.update_stats(yt, history)
        HISTORY.write_text(json.dumps(history[-500:], indent=1, ensure_ascii=False))
        learn.instagram_stats()
        learn.maybe_write_playbook(brain, load_news_history() + history)
        from . import compilation
        compilation.update_stats(yt)
    except Exception as exc:
        log(f"  learning step skipped: {exc}")
    rubric = rubric_for(cfg, publish_slot or slot)
    if rubric:
        log(f"This week's rubric: {rubric['emoji']} {rubric['name']}")
    forced = os.environ.get("FORCE_TOPIC", "").strip()
    picks = ([{"topic": forced, "wikipedia": "", "query": forced}] if forced
             else candidates(brain, history, yt, rubric))

    toon = cartoon_style()
    queue, tried, rounds = list(picks), [], 1
    while queue or (toon and not forced and rounds < 3):
        if not queue:      # nothing passed the checks: new ideas, never another style
            rounds += 1
            log("None of these ideas worked, asking for new ones")
            queue = [t for t in candidates(brain, history, yt, rubric if rounds == 2 else None, tried) if t["topic"] not in tried]
            if not queue:
                break
        pick = queue.pop(0)
        topic = pick["topic"]
        tried.append(topic)
        log(f"Topic: {topic}")
        sources = research.sources_for(topic, pick.get("wikipedia", ""))
        if not sources:
            log("  no encyclopedia article found, next topic")
            continue
        if toon and sum(len(s["text"]) for s in sources) < 5000:
            log("  not enough facts for a whole story, next topic")
            continue
        variant, size = length_variant(cfg, history)
        lo, hi = size["words"]
        log(f"  length: {variant} ({lo}-{hi} words)")
        script, feedback = None, ""
        for attempt in range(4 if toon else 3):
            try:
                draft = (story.write(brain, pick, sources, feedback, words=(lo, hi)) if toon else
                         brain.write_curiosity(pick, sources, feedback, words=(lo, hi)))
            except Exception as exc:
                log(f"  could not write it: {exc}")
                break
            n_words = sum(len(sc["narration"].split()) for sc in draft["scenes"])
            short_ok = attempt >= 2 and n_words >= 0.75 * int(size.get("min", lo - 10))   # last try: close enough
            if n_words < int(size.get("min", lo - 10)) and not short_ok:
                feedback = (f"- The narration has only {n_words} words; it must have {lo}-{hi}. "
                            "Explain the WHY in more depth with more facts from the sources; do not repeat sentences.")
                log(f"  draft {attempt + 1} too short ({n_words} words), asking for a longer one")
                continue
            if n_words > int(size.get("max", hi + 10)):
                feedback = (f"- The narration has {n_words} words; it must have {lo}-{hi}. "
                            "Cut the least important details; keep the hook and the key dates.")
                log(f"  draft {attempt + 1} too long ({n_words} words), asking for a shorter one")
                continue
            grim = story.bad_taste(draft) if toon else []
            if grim:
                feedback = (f"- This is a funny channel for everybody: leave out {', '.join(grim)} and the whole event behind it. No jokes about death, "
                            "accidents or illness. Use another fact from the sources.")
                log(f"  draft {attempt + 1} is not cheerful enough: {', '.join(grim)}")
                continue
            check = brain.verify(draft, sources, compare_headline=False, note=story.CHECK_NOTE if toon else "")
            if toon and not check.get("impressions"):      # the checker forgot half of its job: ask it again, the draft may be fine
                check = brain.verify(draft, sources, compare_headline=False, note=story.CHECK_NOTE)
            if str(check.get("approved")).lower() in {"true", "yes", "1"}:
                script = draft
                break
            feedback = "\n".join(f"- {p}" for p in check.get("problems", []))
            log(f"  fact-check rejected draft {attempt + 1}:\n{feedback}")
        if not script:
            log("  skipping this topic (could not pass the fact-check)")
            continue
        sharp = brain.sharpen(script, pick.get("query", topic), topic)
        if toon:           # the first line belongs to the story: the contest may only change the title
            sharp["scenes"][0]["narration"] = script["scenes"][0]["narration"]
        if _overlap(sharp["scenes"][0]["narration"], script["scenes"][1]["narration"]) > 0.4:
            # the new opening line would just repeat scene 2: keep the original opening, take only the title
            sharp["scenes"][0]["narration"] = script["scenes"][0]["narration"]
        if (sharp["title"], sharp["scenes"][0]["narration"]) != (script["title"], script["scenes"][0]["narration"]):
            if str(brain.verify(sharp, sources, compare_headline=False, note=story.CHECK_NOTE if toon else "").get("approved")).lower() in {"true", "yes", "1"}:
                script = sharp
                log("  the contest winner passed the fact-check")
        script = polish.clean_script(script)
        hook_check = polish.hook_score(script["scenes"][0]["narration"])
        log(f"  title: {script['title']}\n  hook score: {hook_check['score']} ({hook_check['verdict']})"
            f"\n  words: {sum(len(sc['narration'].split()) for sc in script['scenes'])}")
        tags = brain.choose_hashtags(script, youtube.popular_hashtags(yt, script["search_keywords"]), [])
        if rubric:
            script["label"] = rubric.get("label") or rubric["name"].upper()   # the chip at the top of the video
            first = [t for t in rubric.get("hashtags") or [] if t]
            tags = first + [t for t in tags if t.lower() not in [f.lower() for f in first]]
        for t in ("#didyouknow", "#facts"):   # at least 10 hashtags on YouTube (Instagram allows 5)
            if len(tags) < 10 and t not in [x.lower() for x in tags]:
                tags.append(t)
        tags = tags[:12]

        run_dir = render.reset_run_dir()
        video_style = cfg.get("video_style", "dynamic")
        dyn = video_style == "dynamic"
        doc = video_style in ("documentary", "dynamic")
        mood = (script.get("mood") or ("playful" if toon else "mystery")) if doc or toon else ""
        scenes = None   # drawn style: marker drawings instead of clips; None = the usual style
        made = len([h for h in history if h.get("video_id")])
        from . import drawn
        plan = None
        if toon:
            script.update(drawn.recent(history))
            story.tidy(script)
            plan = cartoon.storyboard(brain, script)      # never fails
        elif drawn.wanted(cfg, made):
            script.update(drawn.recent(history))
            scenes = drawn.storyboard(brain, script)
            if not scenes:
                log("  drawn style not possible for this one, using clips and photos")
        if scenes or plan:
            media_list = []
        elif doc:
            # Dec 14 2026 (channel owner's choice): one cinematic AI picture per scene, in the same moody look;
            # when it cannot be made, real archive pictures checked by an AI against the narration.
            # (Dec 2: videos with AI pictures got fewer views; compare "style" doc-v1 against reel-v1.)
            media_list = media.gather(script, run_dir, second=True, place=pick.get("place"), editorial=False,
                                      extra=True, motion3d=True, vet=brain.pick_visuals,
                                      ai_first=bool(cur.get("ai_pictures", False)))
        else:
            # real footage first (Dec 2: the videos with AI pictures got far fewer views); AI pictures as a fallback
            media_list = media.gather(script, run_dir, second=True, place=pick.get("place"), editorial=False,
                                      extra=True, motion3d=True, best_first=True)
        voice_name = pick_voice(cfg, history + [{}] * 3)   # shifted, so it rarely matches the 19:00 news voice
        if doc or toon:
            if toon:      # a natural pace, only as fast as 45-60 seconds need
                n = sum(len(sc["narration"].split()) for sc in script["scenes"])
                cfg = {**cfg, "tts": {**(cfg.get("tts") or {}), "words_per_second": min(2.75, max(2.25, n / 51.0))}}
            audio, timings, words = voice.narrate_best(script["scenes"], voice_name, cfg["voice_speed"], cfg,
                                                       mood, n=len(history) + 3)
            voice_name = voice.voice_label() or voice_name
        else:
            log(f"  voice: {voice_name}")
            audio, timings, words = voice.narrate(script["scenes"], voice_name, cfg["voice_speed"])
        if toon:
            audio, timings, words = voice.fit_length(audio, timings, words, 46.0, 59.0)
        duration = assemble.build_mix(audio, timings, f"{run_dir}/mix.wav", mood=mood, hit=dyn and not toon, words=words,
                                      track=script.get("music", ""), avoid=tuple(script.get("avoid_music") or ()))
        if plan:
            props = cartoon.build_props(cfg, script, plan, timings, words, "run/mix.wav", duration)
        elif scenes:
            props = drawn.build_props(cfg, script, scenes, timings, words, "run/mix.wav", duration)
        else:
            props = assemble.build_props(script, timings, words, media_list, cfg["channel_name"], "run/mix.wav", duration,
                                         doc=doc and not dyn, bright=dyn)
        out = str(OUTPUT / f"explained_{dt.datetime.utcnow():%Y%m%d_%H%M}.mp4")
        render.render(props, out, "CartoonShort" if plan else "IllustratedShort" if scenes else "NewsShort")
        art = (cartoon.cover(cfg, script, plan, str(OUTPUT / "cover.jpg"), len(history), brain) if plan else
               drawn.cover(cfg, script, scenes, str(OUTPUT / "cover.jpg"), len(history), brain) if scenes else None)

        # free-archive pictures need author, licence and link (CC BY / CC BY-SA)
        shown = [x for m in media_list if m for x in [m, m.get("alt")] if x]
        credits = list(dict.fromkeys(f"• {x['credit']}: {x['link']}" for x in shown if x.get("link")))

        def _source(credit: str) -> str:
            for name in ("Pixabay", "Pexels", "NASA", "Wikimedia Commons", "iNaturalist", "DVIDS", "Coverr",
                         "Internet Archive", "Europeana", "Smithsonian"):
                if name in credit:
                    return name
            if credit.startswith("AI-"):
                return "AI-generated images (FLUX)"
            return "Openverse" if " via " in credit else ""
        visuals = sorted({_source(x.get("credit", "")) for x in shown} - {""})
        intro = (f"{rubric['emoji']} {rubric['name']} Week on World in a Shot: new cartoon stories every day."
                 if rubric else "🌍 World in a Shot: true stories, told as tiny cartoons. New ones every day.")
        description = (
            f"{intro}\n\n"
            f"{script['description']}\n\n"
            + (f"💬 {script['question']}\n\n" if script.get("question") else "")
            + "Sources (Wikipedia, CC BY-SA):\n" + "\n".join(f"• {s['title']}: {s['link']}" for s in sources)
            + "\n\nNarration voice is AI-generated. "
            + (cartoon.CREDIT if plan else drawn.CREDIT if scenes else "Maps: Natural Earth.")
            + (" Visuals: " + "; ".join(visuals) + "." if visuals else "")
            + ("\nPhotos and clips (free licences):\n" + "\n".join(credits) if credits else "")
            + (f"\n{assemble.music_credit()}" if assemble.music_credit() else "") + "\n\n" + " ".join(tags)
        )
        caption = instagram.caption_for(script["title"], script["description"], ["Wikipedia"], tags,
                                        script.get("question", ""), cfg.get("youtube_handle", ""),
                                        assemble.music_credit(short=True),
                                        extra_tags=tuple(dict.fromkeys(
                                            list(cur.get("instagram_tags") or ("#geography", "#history"))
                                            + list((rubric or {}).get("hashtags") or []))))
        if dry_run:
            polish.check_caption(caption, script["search_keywords"])
            log("Test mode: not uploading.")
            summary(f"### 🧪 World Explained: {script['title']}\n- Topic: {topic}\n- Voice: {voice_name}")
            return
        publish_at = publish_slot if cfg["privacy"] == "public" else None
        video_id = youtube.upload(yt, out, script["title"], description, tags, "explained", cfg["privacy"],
                                  cfg.get("ai_disclosure", True), publish_at)
        log(f"  done: https://youtube.com/shorts/{video_id}")
        if cur.get("playlist"):
            youtube.add_to_playlist(yt, video_id, cur["playlist"],
                                    "Why the world is the way it is: one surprising fact in under a minute.")
        if rubric:
            same = [h["video_id"] for h in history if h.get("rubric") == rubric["key"] and h.get("video_id")]
            youtube.add_to_playlist(yt, video_id, f"{rubric['emoji']} {rubric['name']} | World Explained",
                                    f"Surprising facts about {rubric['name'].lower()}, explained in under a minute.",
                                    also=same[-30:])
        history.append({"date": dt.datetime.utcnow().isoformat(timespec="minutes"), "topic": topic,
                        "title": script["title"], "video_id": video_id, "publish_at": publish_at, "slot": slot,
                        "sources": [s["link"] for s in sources], "hook": script["scenes"][0]["narration"],
                        "hook_score": hook_check["score"], "voice": voice_name, "seconds": round(duration, 1),
                        "demand": pick.get("demand"), "music": (assemble.LAST_MUSIC or {}).get("title"),
                        "theme": pick.get("theme"), "category": "explained", "length": variant,
                        "words": sum(len(sc["narration"].split()) for sc in script["scenes"]),
                        "seasonal": bool(pick.get("seasonal")), "question": script.get("question", ""),
                        "rubric": (rubric or {}).get("key"), "format": script.get("format"), "style": cartoon.STYLE_TAG if plan else drawn.STYLE_TAG if scenes else "dyn-v1" if dyn else "doc-v1" if doc else "reel-v1", "mood": mood or None,
                        "cover": (art or {}).get("text"), "cover_color": (art or {}).get("color"),
                        "answer": script.get("answer", ""),
                        "facts": " ".join(sc["narration"] for sc in script["scenes"])})
        HISTORY.write_text(json.dumps(history[-500:], indent=1, ensure_ascii=False))
        if toon:
            story.bank_drop(tried)
        if art:
            youtube.set_cover(yt, video_id, art["path"])
        (OUTPUT / "ig.json").write_text(json.dumps({
            "title": script["title"], "slot": slot, "publish_at": publish_at, "video_id": video_id,
            "video": os.path.basename(out), "cover": "cover.jpg" if art else None, "caption": caption, "question": script.get("question", ""),
            "cover_ms": 1500,   # Reel cover: the opening question on screen (Instagram grid)
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        summary(f"### ✅ World Explained: {script['title']}\n- https://youtube.com/shorts/{video_id}\n- Topic: {topic}")
        try:  # after the video is safe: answer viewers who replied to the quiz (YouTube, and Instagram if allowed)
            from . import replies
            replies.run(yt, brain, history)
        except Exception as exc:
            log(f"  replies skipped: {exc}")
        return
    sys.exit("No topic could be turned into a World Explained video this time.")


if __name__ == "__main__":
    due_check() if "--check" in sys.argv else main()
