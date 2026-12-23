"""The whole pipeline: news → story pick → script → fact-check → hashtags → voice → video → YouTube."""
import datetime as dt
import json
import math
import os
import re
import sys

from . import assemble, drawn, instagram, learn, media, news, render, slots, voice, youtube, polish
from .brain import Brain
from .util import OUTPUT, load_config, load_history, log, save_history, DATA

STYLE_TAG = "reel-v1"   # 8 Dec 2026: storytelling rhythm, word flashes, keyword captions (compare views before/after)
DYN_TAG = "dyn-v1"      # 22 Dec 2026: checked real footage, a shot about every 2 s, bright pictures, voice test
DOC_TAG = "doc-v1"      # 14 Dec 2026: documentary style (checked pictures, maps, beat cuts), Gemini voice, mood music


def summary(md: str) -> None:
    """Write a short report that appears on the GitHub run page."""
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(md + "\n")


def pick_voice(cfg: dict, history: list) -> str:
    """A different voice for each Short, in turn (VOICE_OVERRIDE forces one, for tests)."""
    forced = os.environ.get("VOICE_OVERRIDE", "").strip()
    voices = cfg.get("voices") or [cfg["voice"]]
    return forced or voices[len(history) % len(voices)]


def weekly_link(cfg: dict) -> str:
    """The latest Sunday show, or the channel's videos page until the first one is out."""
    try:
        hist = json.loads((DATA / "weekly_history.json").read_text())
        vid = [h for h in hist if h.get("video_id")][-1]["video_id"]
        return f"https://youtu.be/{vid}"
    except Exception:
        return f"https://www.youtube.com/{cfg.get('youtube_handle', '@shottheworld')}/videos"


TECH_NEWS = re.compile(r"\b(AI|A\.I\.|artificial intelligence|chatbots?|OpenAI|Anthropic|ChatGPT|Gemini|Nvidia|Tesla|"
                       r"encryption|hackers?|cyber\w*|chips?|software|startups?|shares|stocks?)\b", re.I)


def rank_by_demand(yt, picks: list) -> list:
    """The editor's order decides; how much people watch Shorts on each topic now only breaks ties.
    (Dec 22 2026: over 80 news Shorts that interest had no link with our own views.) AI, software and company news
    goes last: 27 of them got a median of 35 views, the other stories 85."""
    log("  Measuring how much each topic is watched on YouTube right now…")
    for rank, story in enumerate(picks):
        story["editor_rank"] = rank + 1
        story["demand"] = youtube.shorts_demand(yt, story.get("yt_query") or story["title"])

    def score(story):
        d = story.get("demand")
        views = d["views"] if d else 0
        return (0.05 * math.log10(1 + views) - 0.15 * (story["editor_rank"] - 1)
                - (1.0 if TECH_NEWS.search(story["title"]) else 0.0))

    ranked = sorted(picks, key=score, reverse=True)
    for s in ranked:
        d = s.get("demand") or {}
        log(f"    #{s['editor_rank']} {score(s):5.2f}  views={d.get('views', '?'):>10}  q='{s.get('yt_query')}'  {s['title'][:60]}")
    return ranked


def main() -> None:
    cfg = load_config()
    dry_run = os.environ.get("DRY_RUN", "").lower() == "true"
    if cfg.get("news_shorts", True) is False and not dry_run:
        log("News Shorts are switched off (config: news_shorts); the channel now posts World Explained.")
        return
    history = load_history()
    used_links = {link for h in history for link in h.get("links", [])}
    OUTPUT.mkdir(exist_ok=True)

    slot, publish_slot = None, None
    if slots.uses_slots(cfg):
        slot, publish_slot = slots.choose(cfg, history, slots.is_manual())
        if not slot:
            log("No Short is due right now (the next slot is far away or already filled).")
            summary("### ⏭️ No Short due right now")
            return
        log(f"Making the Short for slot {slot} UTC" + ("" if publish_slot else " (late: publishing right away)"))

    log("1/6 Reading the news…")
    stories = news.fetch_stories(cfg)
    stories = [s for s in stories if s["link"] not in used_links]
    if not stories:
        sys.exit("No fresh stories found in the feeds.")
    news.count_outlets(stories)
    log(f"  {len(stories)} fresh stories")

    brain = Brain(cfg)
    yt = None if dry_run and not os.environ.get("YT_REFRESH_TOKEN") else youtube.service()
    if yt:
        log("Learning from our earlier videos…")
        try:
            learn.update_stats(yt, history)
            learn.instagram_stats()
            learn.maybe_write_playbook(brain, history)
        except Exception as exc:  # learning must never stop a Short
            log(f"  learning step skipped: {exc}")
    log("2/6 Choosing the best stories…")
    trends = youtube.google_trends()
    picks = brain.pick_stories(stories, history, trends)
    if yt and picks:
        picks = rank_by_demand(yt, picks)
    force = os.environ.get("FORCE_STORY", "").strip().lower()
    if dry_run and force:  # test runs only: make a Short about a chosen story
        forced = [s for s in stories if force in s["title"].lower()]
        if forced:
            forced[0]["yt_query"] = forced[0]["title"]
            picks = forced[:1] + [p for p in picks if p is not forced[0]]
            log(f"  test: forcing the story '{forced[0]['title']}'")

    made = 0
    for story in picks[:3]:  # at most 3 stories per run (each costs several AI calls)
        log(f"3/6 Writing: {story['title']}")
        sources = [story] + news.related(story, stories)
        for s in sources:
            s["text"] = news.article_text(s["link"], fallback=f"{s['title']}. {s['summary']}")
        script, feedback = None, ""
        for attempt in range(2):
            draft = brain.write_script(story, sources, feedback)
            check = brain.verify(draft, sources, story["title"])
            if str(check.get("approved")).lower() in {"true", "yes", "1"}:
                script = draft
                break
            feedback = "\n".join(f"- {p}" for p in check.get("problems", []))
            log(f"  fact-check rejected draft {attempt + 1}:\n{feedback}")
        if not script:
            log("  skipping this story (could not pass the fact-check)")
            continue
        # Title and hook contest; the winner must pass the fact-check again, otherwise the checked original stays.
        sharp = brain.sharpen(script, story.get("yt_query", ""), story["title"])
        if (sharp["title"], sharp["scenes"][0]["narration"]) != (script["title"], script["scenes"][0]["narration"]):
            check = brain.verify(sharp, sources, story["title"])
            if str(check.get("approved")).lower() in {"true", "yes", "1"}:
                script = sharp
                log("  the contest winner passed the fact-check")
            else:
                log("  contest winner rejected by the fact-check, keeping the original title and hook: "
                    + "; ".join(check.get("problems", [])))
                script["contest"] = sharp.get("contest")

        # Final polish: same facts, fewer "written by an AI" marks (em dashes, words like "delve"); hook score logged.
        script = polish.clean_script(script)
        hook_check = polish.hook_score(script["scenes"][0]["narration"])
        log(f"  hook score: {hook_check['score']} ({hook_check['verdict']}, weakest: {hook_check['weakest']})")

        log("4/6 Finding trending hashtags…")
        candidates = youtube.popular_hashtags(yt, script["search_keywords"]) if yt else []
        tags = brain.choose_hashtags(script, candidates, trends)
        for t in ("#news", "#worldnews", "#currentevents", "#newsupdate", "#didyouknow"):  # at least 10 on YouTube
            if len(tags) < 10 and t not in [x.lower() for x in tags]:
                tags.append(t)
        log(f"  {' '.join(tags)}")

        log("5/6 Pictures, voice and animation…")
        run_dir = render.reset_run_dir()
        video_style = cfg.get("video_style", "dynamic")
        dyn = video_style == "dynamic"
        doc = video_style in ("documentary", "dynamic")   # both: checked pictures, mood music, natural voice
        mood = script.get("mood", "") if doc else ""
        scenes = None   # drawn style: marker drawings that move; None = clips and photos
        if drawn.wanted(cfg, len(history)):
            script.setdefault("kicker", "")
            script.update(drawn.recent(history))
            scenes = drawn.storyboard(brain, script, news=True)
            if not scenes:
                log("  drawn style not possible for this story, using clips and photos")
        if scenes:
            media_list = []
        elif doc:   # documentary: every picture checked by an AI against the narration; a map when none fits
            log(f"  mood: {mood or '?'}; place: {(script.get('place') or {}).get('label', '-')}")
            # Dec 14 2026: also real clips and photos of the exact subject from Wikimedia Commons, iNaturalist and
            # Openverse (free licences, author credited in the description and on screen)
            media_list = media.gather(script, run_dir, second=True, motion3d=True, vet=brain.pick_visuals,
                                      map_fallback=script.get("place"), extra=True)
        else:
            media_list = media.gather(script, run_dir, second=True, motion3d=True, best_first=True)
        voice_name = pick_voice(cfg, history)
        if doc:
            audio, timings, words = voice.narrate_best(script["scenes"], voice_name, cfg["voice_speed"], cfg,
                                                       mood, n=len(history))
            voice_name = voice.voice_label() or voice_name
        else:
            log(f"  voice: {voice_name}")
            audio, timings, words = voice.narrate(script["scenes"], voice_name, cfg["voice_speed"])
        duration = assemble.build_mix(audio, timings, f"{run_dir}/mix.wav", mood=mood, hit=dyn, words=words,
                                      track=script.get("music", ""), avoid=tuple(script.get("avoid_music") or ()))
        source_names = list(dict.fromkeys(s["source"] for s in sources))
        if scenes:
            props = drawn.build_props(cfg, script, scenes, timings, words, "run/mix.wav", duration)
        else:
            props = assemble.build_props(script, timings, words, media_list, cfg["channel_name"], "run/mix.wav", duration,
                                         doc=doc and not dyn, bright=dyn)
        stamp = dt.datetime.utcnow().strftime("%Y%m%d_%H%M")
        out = str(OUTPUT / f"short_{stamp}_{made + 1}.mp4")
        render.render(props, out, "IllustratedShort" if scenes else "NewsShort")
        art = drawn.cover(cfg, script, scenes, str(OUTPUT / "cover.jpg"), len(history), brain) if scenes else None

        shown = [x for m in media_list if m for x in [m, m.get("alt"), m.get("alt2")] if x]

        def _source(credit: str) -> str:
            for name in ("Pixabay", "Pexels", "NASA", "Wikimedia Commons", "iNaturalist", "DVIDS", "Coverr",
                         "Internet Archive", "Europeana", "Smithsonian"):
                if name in credit:
                    return name
            if credit.startswith("AI"):
                return "AI-generated images (FLUX)"
            return "Openverse" if " via " in credit else ""
        credits = sorted({_source(x.get("credit", "")) for x in shown} - {""})
        # free-archive pictures need author, licence and link (CC BY / CC BY-SA)
        free_credits = list(dict.fromkeys(f"• {x['credit']}: {x['link']}" for x in shown if x.get("link")))
        description = (
            f"{script['description']}\n\n"
            + (f"💬 {script['question']}\n\n" if script.get("question") else "")
            + f"📺 The whole week in 15 stories, every Sunday 19:00 CET: {weekly_link(cfg)}\n\n"
            "Sources:\n" + "\n".join(f"• {s['source']}: {s['link']}" for s in sources) + "\n\n"
            "Narration voice is AI-generated."
            + (f" {drawn.CREDIT}" if scenes else "")
            + (" Visuals: " + "; ".join(credits) + "." if credits else "")
            + ("\nPhotos and clips (free licences):\n" + "\n".join(free_credits) if free_credits else "")
            + (f"\n{assemble.music_credit()}" if assemble.music_credit() else "") + "\n\n" + " ".join(tags)
        )

        video_id = None
        publish_at = None
        if dry_run:
            polish.check_caption(instagram.caption_for(script["title"], script["description"], source_names, tags,
                                                       script.get("question", ""), cfg.get("youtube_handle", ""),
                                                       assemble.music_credit(short=True)), script["search_keywords"])
            log("6/6 Test mode: not uploading (download the video from the GitHub run page)")
        else:
            publish_at = publish_slot if cfg["privacy"] == "public" else None
            when = f"scheduled for {publish_at} (UTC)" if publish_at else cfg["privacy"]
            log(f"6/6 Uploading to YouTube, {when}…")
            video_id = youtube.upload(yt, out, script["title"], description, tags, script["category"],
                                      cfg["privacy"], cfg.get("ai_disclosure", True), publish_at)
            log(f"  done: https://youtube.com/shorts/{video_id}")
            history.append({
                "date": dt.datetime.utcnow().isoformat(timespec="minutes"),
                "title": script["title"],
                "links": [s["link"] for s in sources],
                "video_id": video_id,
                "publish_at": publish_at,
                "slot": slot,
                # what the bot decided, so it can learn later which choices bring views
                "category": script["category"],
                "hook": script["scenes"][0]["narration"],
                "words": sum(len(sc["narration"].split()) for sc in script["scenes"]),
                "seconds": round(duration, 1),
                "demand": story.get("demand"),
                "editor_rank": story.get("editor_rank"),
                "contest": script.get("contest"),
                "hook_score": hook_check["score"],
                "voice": voice_name,
                "music": (assemble.LAST_MUSIC or {}).get("title"),
                "mood": mood or None,
                "cover": (art or {}).get("text"), "cover_color": (art or {}).get("color"),
                "style": drawn.STYLE_TAG if scenes else DYN_TAG if dyn else DOC_TAG if doc else STYLE_TAG,
            })
            save_history(history)
            if art:
                youtube.set_cover(yt, video_id, art["path"])
            # The same video goes to Instagram as a Reel (a separate step, only if Instagram is set up).
            (OUTPUT / "ig.json").write_text(json.dumps({
                "title": script["title"], "slot": slot, "publish_at": publish_at, "video_id": video_id,
                "video": os.path.basename(out), "cover": "cover.jpg" if art else None,
                "caption": instagram.caption_for(script["title"], script["description"], source_names, tags,
                                                 script.get("question", ""), cfg.get("youtube_handle", ""),
                                                 assemble.music_credit(short=True)),
                "question": script.get("question", ""),
            }, ensure_ascii=False, indent=1), encoding="utf-8")

        link = f"https://youtube.com/shorts/{video_id}" if video_id else "(test mode – see Artifacts below)"
        summary(f"### ✅ {script['title']}\n- Video: {link}\n- Privacy: {cfg['privacy']}"
                f"{' (goes live ' + publish_at + ' UTC)' if not dry_run and publish_at else ''}\n"
                f"- Hashtags: {' '.join(tags)}\n- Sources: {', '.join(source_names)}\n")
        made += 1
        if made >= int(cfg.get("videos_per_run", 1)):
            break

    if made == 0:
        sys.exit("No video was made today (no story passed the fact-check).")


if __name__ == "__main__":
    main()
