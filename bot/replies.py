"""Answers viewers under our World Explained videos: guesses to the quiz question ("Correct! 🎉" / "Close, it's
11!"), questions the video's facts can answer, and kind reactions. YouTube always; Instagram too when the token
has the comments permission. Runs after each World Explained video is published (bot/curiosity.py).

Safe by design: replies use ONLY the facts of that video (its narration and quiz answer); spam, insults, links,
arguments about politics or religion and anything unclear get no reply; no links in our replies; at most
MAX_PER_RUN replies per run; every comment is considered once (data/replies.json).
"""
import datetime as dt
import json
import re

from .util import DATA, log

STATE = DATA / "replies.json"
MAX_PER_RUN = 12
VIDEO_DAYS = 14        # videos younger than this
COMMENT_DAYS = 7       # comments younger than this


def _load_state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {"done": []}


def _save_state(state: dict) -> None:
    state["done"] = state["done"][-5000:]
    STATE.write_text(json.dumps(state, indent=0))


def _age_days(when: str) -> float:
    try:
        t = dt.datetime.fromisoformat(str(when).replace("Z", "+00:00").replace("+0000", "+00:00"))
    except ValueError:
        return 999
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    return (dt.datetime.now(dt.timezone.utc) - t).total_seconds() / 86400


def _videos(history: list) -> dict:
    """Recent published curiosity videos (and weekly compilations) with what a reply may say about them."""
    out = {}
    for h in history:
        when = h.get("publish_at") or h.get("slot") or h.get("date")
        if h.get("video_id") and 0 <= _age_days(when) <= VIDEO_DAYS:
            out[h["video_id"]] = {"title": h.get("title", ""), "question": h.get("question", ""),
                                  "answer": h.get("answer", ""), "facts": h.get("facts") or h.get("hook", "")}
    try:
        for c in json.loads((DATA / "compilation_history.json").read_text()):
            if c.get("video_id") and 0 <= _age_days(c.get("publish_at") or c.get("date")) <= VIDEO_DAYS:
                out[c["video_id"]] = {"title": c.get("title", ""), "question": c.get("question", ""), "answer": "",
                                      "facts": "Chapters: " + "; ".join(c.get("chapters", []))}
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return out


# ------------------------------------------------------------------ YouTube
def _youtube_comments(yt, videos: dict, done: set) -> list:
    me = yt.channels().list(part="id", mine=True).execute()["items"][0]["id"]
    found = []

    def author(c):
        return (c["snippet"].get("authorChannelId") or {}).get("value")

    for vid in videos:
        try:
            res = yt.commentThreads().list(part="snippet,replies", videoId=vid, maxResults=50, order="time",
                                           textFormat="plainText").execute()
        except Exception as exc:   # comments off, video private or deleted
            log(f"  comments of {vid} not readable: {str(exc)[:100]}")
            continue
        for th in res.get("items", []):
            top = th["snippet"]["topLevelComment"]
            replies = (th.get("replies") or {}).get("comments", [])
            if author(top) == me:
                # our quiz question: viewers answer it in its replies
                if th["snippet"].get("totalReplyCount", 0) > len(replies):
                    try:
                        replies = yt.comments().list(part="snippet", parentId=th["id"], maxResults=100,
                                                     textFormat="plainText").execute().get("items", [])
                    except Exception:
                        pass
                for r in replies:
                    s = r["snippet"]
                    if author(r) != me and r["id"] not in done and _age_days(s["publishedAt"]) <= COMMENT_DAYS:
                        found.append({"key": f"yt:{r['id']}", "platform": "youtube", "video": vid,
                                      "thread": th["id"], "mention": s.get("authorDisplayName", ""),
                                      "text": s.get("textDisplay", "")})
                continue
            s = top["snippet"]
            if (top["id"] in done or any(author(r) == me for r in replies)
                    or _age_days(s["publishedAt"]) > COMMENT_DAYS):
                continue
            found.append({"key": f"yt:{top['id']}", "platform": "youtube", "video": vid, "thread": th["id"],
                          "mention": "", "text": s.get("textDisplay", "")})
    return found


def _youtube_reply(yt, c: dict, text: str) -> None:
    if c["mention"]:
        text = f"@{c['mention'].lstrip('@')} {text}"
    yt.comments().insert(part="snippet", body={"snippet": {"parentId": c["thread"], "textOriginal": text}}).execute()


# ------------------------------------------------------------------ Instagram
def _instagram_comments(videos: dict, done: set) -> tuple:
    """(comments, token, account); empty when Instagram is not set up or the token may not read comments."""
    from . import instagram
    try:
        hist = json.loads((DATA / "ig_history.json").read_text())
        token, acc = instagram.get_token(renew=False)
    except (SystemExit, Exception):
        return [], None, None
    found = []
    for h in hist[-60:]:
        vid = h.get("youtube")
        if not h.get("media_id") or vid not in videos:
            continue
        r = instagram._call("GET", f"{acc['api']}/{h['media_id']}/comments", token,
                            fields="id,text,username,timestamp,replies{username}")
        if not r.ok:
            log(f"  Instagram comments not available: {r.text[:160]}")
            return [], None, None
        for c in r.json().get("data", []):
            replied = any(x.get("username") == acc.get("username") for x in (c.get("replies") or {}).get("data", []))
            if (c.get("username") == acc.get("username") or replied or f"ig:{c['id']}" in done
                    or _age_days(c.get("timestamp", "")) > COMMENT_DAYS):
                continue
            found.append({"key": f"ig:{c['id']}", "platform": "instagram", "video": vid, "id": c["id"],
                          "mention": "", "text": c.get("text", "")})
    return found, token, acc


# ------------------------------------------------------------------ the replies
def _ask(brain, prompt: str) -> dict | None:
    """Quick AI call that never blocks a run: Gemini briefly, then Cloudflare, else nothing."""
    try:
        return brain._ask_gemini(prompt, 0.4, patience=60)
    except Exception as exc:
        log(f"  replies: Gemini not available ({str(exc)[:80]})")
    try:
        return brain._ask_cloudflare(prompt, 0.4)
    except Exception as exc:
        log(f"  replies: no AI available now ({str(exc)[:80]}); trying again next time")
        return None


def write_replies(brain, comments: list, videos: dict) -> dict:
    used = {c["video"] for c in comments}
    vids = "\n\n".join(
        f"VIDEO {v}: \"{videos[v]['title']}\"\nOur quiz question: {videos[v]['question'] or '(none)'}\n"
        f"Correct answer: {videos[v]['answer'] or '(not given: do not judge answers)'}\nFacts of the video: "
        f"{videos[v]['facts'][:1500] or '(only the title)'}" for v in used)
    items = "\n".join(f"[{c['key']}] (under VIDEO {c['video']}) {c['text'][:400]!r}" for c in comments)
    prompt = f"""You manage the comments of "World in a Shot", an English YouTube and Instagram channel of one-minute
videos that explain surprising facts about the world. Write short, warm replies to these viewer comments.

{vids}

COMMENTS
{items}

RULES
- Max 25 words, plain text, 0-1 emoji, no hashtags, no links, never mention AI, never ask them to subscribe.
- A guess to our quiz question: say clearly if it is right ("Correct! 🎉 ...") or kindly give the right answer
  ("Close! It's actually ..."), using ONLY the correct answer given above. If no correct answer is given, thank them
  without judging.
- A question the facts answer: answer it briefly from the facts. Otherwise say you are not sure, never guess.
- A nice reaction: thank them briefly, optionally with one extra fact taken from the facts.
- Use ONLY the facts above. Never invent numbers, dates or names.
- Reply "" (no reply) to spam, insults, links, self-promotion, sexual content, personal data, arguments about politics,
  religion or a conflict, criticism you would have to argue with, and anything unclear. Never argue.
- Reply in the language of the comment.

Return JSON: {{"replies": [{{"id": "<the id in brackets>", "reply": "<text or empty>"}}]}}"""
    res = _ask(brain, prompt)
    if res is None:
        return {}
    out = {}
    for r in res.get("replies", []) if isinstance(res, dict) else []:
        if not isinstance(r, dict):
            continue
        text = re.sub(r"\s+", " ", str(r.get("reply") or "")).strip()
        bad = re.search(r"https?://|www\.|\.com\b|@|#", text) or len(text) > 220
        out[str(r.get("id", ""))] = "" if bad else text
    return out


def run(yt, brain, history: list, dry: bool = False) -> int:
    videos = _videos(history)
    if not videos:
        return 0
    state = _load_state()
    done = set(state["done"])
    comments = _youtube_comments(yt, videos, done)
    ig_comments, token, acc = _instagram_comments(videos, done)
    comments = (comments + ig_comments)[:MAX_PER_RUN]
    if not comments:
        log("  replies: no new viewer comments")
        return 0
    log(f"  replies: {len(comments)} new viewer comments")
    answers = write_replies(brain, comments, videos)
    if not answers:
        return 0
    sent = 0
    for c in comments:
        text = answers.get(c["key"], "")
        if text and not dry:
            try:
                if c["platform"] == "youtube":
                    _youtube_reply(yt, c, text)
                else:
                    from . import instagram
                    r = instagram._call("POST", f"{acc['api']}/{c['id']}/replies", token, message=text)
                    if not r.ok:
                        raise RuntimeError(r.text[:160])
                sent += 1
            except Exception as exc:
                log(f"    could not reply to {c['key']}: {str(exc)[:120]}")
                continue
        log(f"    {c['platform']}: {c['text'][:60]!r} -> {text or '(no reply)'}")
        if not dry:
            state["done"].append(c["key"].split(":", 1)[1] if c["platform"] == "youtube" else c["key"])
    if not dry:
        _save_state(state)
    log(f"  replies: {sent} sent")
    return sent
