"""World Explained weekly compilation: every Sunday, the week's curiosity Shorts in ONE long 16:9 video with
chapters, published at 09:00 New York time. Long videos build the watch hours the YouTube Partner Program counts
(Shorts-feed views do not) and earn more per view. No AI is used: it reuses the videos already made.

Each World Explained Short is kept as an asset of the GitHub release "curiosity-archive" (curiosity.yml);
assets older than compilation.keep_days are deleted after a compilation.

  python -m bot.compilation --check     # is a compilation due? (writes due=true/false)
  python -m bot.compilation             # build and upload (DRY_RUN=true: build only)
Settings: config.yaml -> compilation.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

import requests

from .util import ASSETS, DATA, OUTPUT, ROOT, load_config, log

HISTORY = DATA / "compilation_history.json"
CURIOSITY = DATA / "curiosity_history.json"
RELEASE = "curiosity-archive"
WORK = ROOT / "compilation_work"
W, H = 1920, 1080
FG_W = 608                      # the vertical Short, scaled to the full height (1080 x 9/16)
FG_X = (W - FG_W) // 2
ACCENT = (56, 189, 248)         # World Explained sky blue
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def _cfg() -> dict:
    c = {"enabled": True, "start_date": "2026-11-30", "weekday": 6, "publish_time": "09:00",
         "timezone": "America/New_York", "min_videos": 8, "max_videos": 30, "keep_days": 28,
         "playlist": "World Explained: the week in curiosities"}
    c.update(load_config().get("compilation") or {})
    return c


def _load(path) -> list:
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _when(entry: dict) -> dt.datetime | None:
    raw = entry.get("publish_at") or entry.get("slot") or entry.get("date")
    try:
        t = dt.datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def _publish_dt(c: dict, now_local: dt.datetime) -> dt.datetime:
    h, m = (int(x) for x in c["publish_time"].split(":"))
    return now_local.replace(hour=h, minute=m, second=0, microsecond=0)


def picks(c: dict, now: dt.datetime) -> list:
    """Curiosity Shorts already public and not yet in a compilation, oldest first."""
    done = _load(HISTORY)
    since = max([dt.datetime.fromisoformat(d["cutoff"]) for d in done if d.get("cutoff")] +
                [dt.datetime.fromisoformat(c["start_date"] + "T00:00:00+00:00")])
    out = [h for h in _load(CURIOSITY) if h.get("video_id") and not h.get("skipped")
           and _when(h) and since <= _when(h) <= now]
    return sorted(out, key=_when)


def due(now: dt.datetime | None = None) -> bool:
    c = _cfg()
    now = now or dt.datetime.now(dt.timezone.utc)
    local = now.astimezone(ZoneInfo(c["timezone"]))
    if not c["enabled"] or local.weekday() != int(c["weekday"]):
        return False
    if local < _publish_dt(c, local) - dt.timedelta(hours=3):   # build from 06:00 for a 09:00 premiere
        return False
    if any(d.get("week") == local.date().isoformat() for d in _load(HISTORY)):
        return False
    n = len(picks(c, now))
    log(f"  {n} Shorts available for this week's compilation (minimum {c['min_videos']})")
    return n >= int(c["min_videos"])


def due_check() -> None:
    test = os.environ.get("DRY_RUN", "").lower() == "true"
    ok = test or due()
    log(f"Weekly compilation due: {ok}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as fh:
            fh.write(f"due={'true' if ok else 'false'}\n")


def update_stats(yt) -> None:
    """Views of the compilations (called in the World Explained learning step)."""
    hist = _load(HISTORY)
    if hist:
        from . import learn
        learn.update_stats(yt, hist)
        HISTORY.write_text(json.dumps(hist, indent=1, ensure_ascii=False))


# ------------------------------------------------------------------ archive (GitHub release assets)
def _gh() -> tuple[str, dict]:
    repo = os.environ.get("GITHUB_REPOSITORY", "Matchup25/shorts-bot")
    token = os.environ.get("GITHUB_TOKEN", "")
    headers = {"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {token}"} if token else {})}
    return f"https://api.github.com/repos/{repo}", headers


def archive_assets() -> list:
    api, headers = _gh()
    r = requests.get(f"{api}/releases/tags/{RELEASE}", headers=headers, timeout=30)
    if not r.ok:
        log(f"  no archive yet ({r.status_code})")
        return []
    rel_id, assets, page = r.json()["id"], [], 1
    while True:
        res = requests.get(f"{api}/releases/{rel_id}/assets", headers=headers, timeout=30,
                           params={"per_page": 100, "page": page}).json()
        assets += res
        if len(res) < 100:
            return assets
        page += 1


def _download(url: str, path) -> bool:
    try:
        with requests.get(url, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(path, "wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
        return True
    except requests.RequestException as exc:
        log(f"  download failed: {exc}")
        return False


def prune(assets: list, keep_days: int) -> None:
    api, headers = _gh()
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=keep_days)
    old = [a for a in assets if dt.datetime.fromisoformat(a["created_at"].replace("Z", "+00:00")) < cutoff]
    for a in old:
        requests.delete(f"{api}/releases/assets/{a['id']}", headers=headers, timeout=30)
    if old:
        log(f"  archive: {len(old)} videos older than {keep_days} days removed")


# ------------------------------------------------------------------ pictures
def _fonts():
    from PIL import ImageFont
    fonts = ASSETS / "fonts"

    def body(size, weight=800):
        f = ImageFont.truetype(str(fonts / "Montserrat.ttf"), size)
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
        return f
    return (lambda size: ImageFont.truetype(str(fonts / "Anton-Regular.ttf"), size)), body


def _plain(text: str) -> str:
    """Text the fonts can draw (no emoji or flags)."""
    text = "".join(ch for ch in text if ord(ch) < 0x2000 or ch in "–—’‘“”…")
    return re.sub(r"\s+", " ", text).strip()


def _wrap(draw, text: str, font, width: int, max_lines: int) -> list:
    lines, line = [], ""
    for word in text.split():
        test = f"{line} {word}".strip()
        if draw.textlength(test, font=font) <= width or not line:
            line = test
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".,;:") + "…"
    return lines


def panel(path, number: int, total: int, title: str, theme: str, week: str, rubric: dict | None = None) -> None:
    """Transparent 1920x1080 overlay: chapter on the left, channel and week on the right."""
    from PIL import Image, ImageDraw
    head, body = _fonts()
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # soft dark panels so the text reads well on any background
    d.rectangle([0, 0, FG_X, H], fill=(6, 10, 20, 120))
    d.rectangle([FG_X + FG_W, 0, W, H], fill=(6, 10, 20, 120))
    x, width = 70, FG_X - 120
    d.text((x, 90), (rubric or {}).get("label") or "WORLD EXPLAINED", font=body(30, 800), fill=ACCENT + (255,))
    d.text((x, 140), f"#{number}", font=head(190), fill=(255, 255, 255, 255))
    d.text((x + 8, 392), f"OF {total}", font=body(30, 700), fill=(200, 210, 225, 255))
    y = 470
    for ln in _wrap(d, _plain(title), body(50, 800), width, 5):
        d.text((x, y), ln, font=body(50, 800), fill=(255, 255, 255, 255))
        y += 66
    if theme:
        f = body(26, 700)
        label = _plain(theme).upper()
        tw = d.textlength(label, font=f)
        d.rounded_rectangle([x, y + 24, x + tw + 36, y + 24 + 50], radius=25, fill=ACCENT + (235,))
        d.text((x + 18, y + 34), label, font=f, fill=(6, 10, 20, 255))
    # right side
    rx, rw = FG_X + FG_W + 60, W - (FG_X + FG_W) - 120
    logo = ROOT / "video" / "public" / "brand" / "logo.png"
    if logo.exists():
        lg = Image.open(logo).convert("RGBA").resize((150, 150))
        img.alpha_composite(lg, (rx + (rw - 150) // 2, 90))
    f = head(70)
    tw = d.textlength("WORLD IN A SHOT", font=f)
    d.text((rx + (rw - tw) / 2, 265), "WORLD IN A SHOT", font=f, fill=(255, 255, 255, 255))
    y = 400
    what = (rubric or {}).get("facts", "things").upper()
    for ln in _wrap(d, f"{total} {what} YOU DIDN'T KNOW" + ("" if rubric else " THIS WEEK"), body(40, 800), rw, 3):
        tw = d.textlength(ln, font=body(40, 800))
        d.text((rx + (rw - tw) / 2, y), ln, font=body(40, 800), fill=ACCENT + (255,))
        y += 54
    tw = d.textlength(week, font=body(30, 600))
    d.text((rx + (rw - tw) / 2, y + 20), week, font=body(30, 600), fill=(220, 228, 240, 255))
    y = 900
    for ln in _wrap(d, "New curiosities every day: subscribe!", body(28, 700), rw, 2):
        tw = d.textlength(ln, font=body(28, 700))
        d.text((rx + (rw - tw) / 2, y), ln, font=body(28, 700), fill=(255, 255, 255, 230))
        y += 40
    img.save(path)


def thumbnail(first_clip, path, total: int, rubric: dict | None = None) -> None:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
    head, body = _fonts()
    frame = WORK / "thumb_frame.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "3", "-i", str(first_clip), "-frames:v", "1", str(frame)],
                   check=False)
    if frame.exists():
        bg = Image.open(frame).convert("RGB")
        scale = 1280 / bg.width
        bg = bg.resize((1280, int(bg.height * scale)))
        top = max(0, (bg.height - 720) // 2)
        bg = bg.crop((0, top, 1280, top + 720)).filter(ImageFilter.GaussianBlur(2))
        bg = ImageEnhance.Brightness(bg).enhance(0.55)
    else:
        bg = Image.new("RGB", (1280, 720), (8, 14, 28))
    img = bg.convert("RGBA")
    d = ImageDraw.Draw(img)
    d.text((60, 40), str(total), font=head(300), fill=ACCENT + (255,), stroke_width=4, stroke_fill=(0, 0, 0, 255))
    line1, line2 = ((rubric["facts"].upper(), "YOU DIDN'T KNOW") if rubric and rubric.get("facts")
                    else ("THINGS YOU", "DIDN'T KNOW"))
    for text, y, color in ((line1, 390, (255, 255, 255, 255)), (line2, 545, (255, 225, 80, 255))):
        size = 130
        while size > 70 and d.textlength(text, font=head(size)) > 1160:   # long rubric names: smaller letters
            size -= 6
        d.text((60, y + (130 - size) // 2), text, font=head(size), fill=color, stroke_width=4,
               stroke_fill=(0, 0, 0, 255))
    logo = ROOT / "video" / "public" / "brand" / "logo.png"
    if logo.exists():
        img.alpha_composite(Image.open(logo).convert("RGBA").resize((170, 170)), (1080, 30))
    img.convert("RGB").save(path, quality=92)


# ------------------------------------------------------------------ video
def _probe(path) -> tuple[float, bool]:
    res = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True)
    info = json.loads(res.stdout)
    audio = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
    return float(info["format"]["duration"]), audio


def encode(src, overlay, out) -> float:
    """One Short -> a 16:9 chapter: blurred copy behind, the Short in the middle, the panel on top."""
    _, audio = _probe(src)
    graph = (
        "[0:v]fps=30,split=2[a][b];"
        "[a]scale=108:192,crop=108:61:0:65,boxblur=6:2,scale=1920:1080:flags=bicubic,"
        "eq=brightness=-0.12:saturation=1.15[bg];"
        f"[b]scale={FG_W}:{H}:flags=lanczos,setsar=1[fg];"
        f"[bg][fg]overlay={FG_X}:0[v1];[v1][1:v]overlay=0:0,format=yuv420p[v]"
    )
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-i", str(overlay)]
    if audio:
        graph += ";[0:a]aresample=48000,aformat=channel_layouts=stereo[au]"
    else:  # never expected, but every chapter must have sound for the joining step
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        graph += ";[2:a]anull[au]"
    cmd += ["-filter_complex", graph, "-map", "[v]", "-map", "[au]", "-shortest",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", "30", "-g", "60",
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", str(out)]
    subprocess.run(cmd, check=True)
    return _probe(out)[0]


def _ts(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _range_label(start: dt.date, end: dt.date) -> str:
    if start.month == end.month:
        return f"{MONTHS[start.month - 1]} {start.day} – {end.day}, {end.year}"
    if start.year == end.year:
        return f"{MONTHS[start.month - 1]} {start.day} – {MONTHS[end.month - 1]} {end.day}, {end.year}"
    return f"{MONTHS[start.month - 1]} {start.day}, {start.year} – {MONTHS[end.month - 1]} {end.day}, {end.year}"


def build(chosen: list, week: str, rubric: dict | None = None) -> tuple:
    """Download, convert and join the Shorts. Returns (video path, chapter list, list of [entry, start])."""
    WORK.mkdir(exist_ok=True)
    assets = {a["name"]: a for a in archive_assets()}
    ready = []
    for h in chosen:
        a = assets.get(f"{h['video_id']}.mp4")
        src = WORK / f"src_{h['video_id']}.mp4"
        if a and _download(a["browser_download_url"], src):
            ready.append((h, src))
        else:
            log(f"  not in the archive, left out: {h['title']}")
    total = len(ready)
    jobs = []
    for i, (h, src) in enumerate(ready, start=1):
        ov = WORK / f"panel_{i:02d}.png"
        panel(ov, i, total, h.get("title", ""), h.get("theme") or "", week, rubric)
        jobs.append((src, ov, WORK / f"part_{i:02d}.mp4"))
    log(f"  converting {total} Shorts to 16:9 chapters…")
    with ThreadPoolExecutor(max_workers=2) as pool:
        lengths = list(pool.map(lambda j: encode(*j), jobs))
    listing = WORK / "parts.txt"
    listing.write_text("".join(f"file '{j[2].name}'\n" for j in jobs))
    OUTPUT.mkdir(exist_ok=True)
    out = OUTPUT / f"compilation_{dt.date.today():%Y%m%d}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy",
                    "-movflags", "+faststart", str(out)], check=True, cwd=WORK)
    chapters, t = [], 0.0
    for (h, _), sec in zip(ready, lengths):
        chapters.append((t, h))
        t += sec
    if ready:
        thumbnail(ready[0][1], WORK / "thumb.jpg", total, rubric)
    log(f"  video ready: {total} chapters, {t / 60:.1f} minutes")
    return out, chapters, t


def _music_credit(title: str) -> str:
    """'"Title" by Artist (link)' (assets/music/tracks.json)."""
    try:
        cat = json.loads((ASSETS / "music" / "tracks.json").read_text())["tracks"].values()
    except Exception:
        cat = []
    info = next((i for i in cat if i.get("title") == title), {})
    return f'"{title}" by {info.get("artist", "Tanner Helland")} ({info.get("link", "github.com/tannerhelland/free-music")})'


def describe(chapters: list, week: str, total_sec: float, rubric: dict | None = None) -> tuple[str, str, list]:
    n = len(chapters)
    title = (f"{n} {rubric['facts']} You Didn't Know {rubric.get('emoji', '')} | {week}".replace("  ", " ")
             if rubric and rubric.get("facts") else f"{n} Things You Didn't Know About the World | {week}")
    chapter_lines = [f"{_ts(t)} {h['title']}" for t, h in chapters]
    short_lines = [f"{i}. {h['title']}: https://youtube.com/shorts/{h['video_id']}"
                   for i, (_, h) in enumerate(chapters, start=1)]
    links = list(dict.fromkeys(s for _, h in chapters for s in h.get("sources", [])))
    music = sorted({h["music"] for _, h in chapters if h.get("music")})
    credits = ("Narration voices are AI-generated. Maps: Natural Earth. Footage: Pixabay and Pexels contributors"
               + (f". Music (excerpts, tempo adjusted): {', '.join(_music_credit(m) for m in music)}. Licensed under "
                  "CC BY 4.0 (creativecommons.org/licenses/by/4.0)" if music else "") + ".")
    about = f"{rubric['name'].lower()}" if rubric else "how the world works"
    head = (f"{n} surprising facts about {about}, from this week's World Explained Shorts, in one "
            f"{max(1, round(total_sec / 60))}-minute video.\n💬 Which one surprised you most? Tell us its number 👇\n\n"
            "Chapters:\n" + "\n".join(chapter_lines) + "\n\n")
    tags = list(dict.fromkeys((rubric or {}).get("hashtags", []) + [
        "#didyouknow", "#facts", "#funfacts", "#worldexplained", "#trivia", "#curiosity", "#learnsomethingnew",
        "#knowledge", "#explained", "#worldinashot"]))[:12]
    tail = f"\n\n{credits}\n\nNew curiosities every day: subscribe!\n\n" + " ".join(tags)
    shorts = "Watch them as Shorts (each description lists its sources and photo credits):\n" + "\n".join(short_lines)
    sources = "\n\nSources (Wikipedia, CC BY-SA):\n" + "\n".join(f"• {u}" for u in links)
    note = "Sources: Wikipedia (CC BY-SA), listed in each Short's description."
    # YouTube allows ~5,000 characters: drop the least important part first (sources must stay credited)
    for body in (head + shorts + sources + tail,
                 head.rstrip("\n") + "\n\nEvery chapter is also a Short on our channel." + sources + tail,
                 head + shorts + "\n\n" + note + tail,
                 head + note + tail):
        if len(body) <= 4900:
            break
    return title[:100], body[:4900], chapter_lines


def week_rubric(chosen: list) -> dict | None:
    """The rubric most of the week's Shorts belong to (at least 60% of them), from config.yaml."""
    keys = [h.get("rubric") for h in chosen if h.get("rubric")]
    if not keys:
        return None
    key = max(set(keys), key=keys.count)
    if keys.count(key) < 0.6 * len(chosen):
        return None
    r = ((load_config().get("curiosity") or {}).get("rubrics") or {}).get(key)
    return {**r, "key": key} if r else None


def _already_uploaded(yt, title: str) -> str | None:
    """Safety net against a double upload: the id of a recent upload with this title, if any."""
    try:
        ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
        uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
        items = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=15).execute().get("items", [])
        return next((i["snippet"]["resourceId"]["videoId"] for i in items if i["snippet"]["title"] == title), None)
    except Exception:
        return None


def main() -> None:
    from . import youtube
    c = _cfg()
    test = os.environ.get("DRY_RUN", "").lower() == "true"
    now = dt.datetime.now(dt.timezone.utc)
    local = now.astimezone(ZoneInfo(c["timezone"]))
    if not test and not due(now):
        log("No compilation is due right now.")
        return
    chosen = picks(c, now)[-int(c["max_videos"]):]
    if not chosen:
        sys.exit("No World Explained Shorts to put in a compilation.")
    # the week's most watched Short opens the video (the first minute decides if people stay), then the rest in order
    best = max(chosen, key=lambda h: ((h.get("stats") or {}).get("latest") or {}).get("view", 0))
    ordered = [best] + [h for h in chosen if h is not best]
    zone = ZoneInfo(c["timezone"])
    week = _range_label(_when(chosen[0]).astimezone(zone).date(), _when(chosen[-1]).astimezone(zone).date())
    log(f"Weekly compilation: {len(ordered)} Shorts ({week})")
    rubric = week_rubric(chosen)
    if rubric:
        log(f"  rubric of the week: {rubric['name']}")
    video, chapters, seconds = build(ordered, week, rubric)
    if len(chapters) < (1 if test else int(c["min_videos"])):
        sys.exit(f"Only {len(chapters)} Shorts could be used: no compilation this week.")
    title, description, chapter_lines = describe(chapters, week, seconds, rubric)
    log(f"  title: {title}")
    if test:
        log("Test mode: not uploading.\n" + description)
        return
    cfg = load_config()
    publish = _publish_dt(c, local)
    publish_at = None
    if publish > local + dt.timedelta(minutes=10):
        publish_at = publish.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    yt = youtube.service()
    tags = ["did you know", "facts", "fun facts", "world explained", "geography", "history", "science",
            "curiosities", "things you didn't know", "world in a shot"]
    vid = _already_uploaded(yt, title)
    fresh = not vid
    if vid:
        log(f"  already on the channel (https://youtube.com/watch?v={vid}): only recording it")
    else:
        vid = youtube.upload(yt, str(video), title, description, tags, "explained", "public",
                             cfg.get("ai_disclosure", True), publish_at)
        log(f"  uploaded: https://youtube.com/watch?v={vid} (goes live {publish_at or 'now'})")
    thumb = WORK / "thumb.jpg"
    if fresh and thumb.exists():
        try:
            from googleapiclient.http import MediaFileUpload
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb), mimetype="image/jpeg")).execute()
            log("  custom thumbnail set")
        except Exception as exc:
            log(f"  thumbnail not set (verify the channel at youtube.com/verify to allow it): {str(exc)[:160]}")
    if fresh and c.get("playlist"):
        youtube.add_to_playlist(yt, vid, c["playlist"], "Every Sunday: all the week's World Explained curiosities "
                                                       "in one video.",
                                also=[d.get("video_id") for d in _load(HISTORY)][-30:])
    hist = _load(HISTORY)
    hist.append({"week": local.date().isoformat(), "cutoff": now.isoformat(timespec="seconds"),
                 "date": now.isoformat(timespec="minutes"), "publish_at": publish_at, "video_id": vid,
                 "title": title, "count": len(chapters), "minutes": round(seconds / 60, 1),
                 "shorts": [h["video_id"] for _, h in chapters], "chapters": chapter_lines,
                 "question": "Which one surprised you most? Tell us its number"})
    HISTORY.write_text(json.dumps(hist[-100:], indent=1, ensure_ascii=False))
    try:
        prune(archive_assets(), int(c["keep_days"]))
    except Exception as exc:
        log(f"  archive clean-up skipped: {exc}")
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a") as fh:
            fh.write(f"### ✅ {title}\n- https://youtube.com/watch?v={vid}\n- goes live: {publish_at or 'now'}\n"
                     f"- {len(chapters)} chapters, {seconds / 60:.1f} minutes\n")


if __name__ == "__main__":
    due_check() if "--check" in sys.argv else main()
