"""After a Short is published: wait until it goes live, then post its discussion question as a comment.

  python -m bot.golive wait     --meta output/ig.json   (sleeps until the publishing time, at most ~5.5 hours)
  python -m bot.golive comment  --meta output/ig.json
"""
import argparse
import datetime as dt
import json
import os
import time

from . import youtube
from .util import log

MAX_WAIT = dt.timedelta(hours=5, minutes=40)


def wait(meta: dict) -> None:
    when = meta.get("publish_at")
    if not when:
        return
    left = dt.datetime.fromisoformat(when.replace("Z", "+00:00")) - dt.datetime.now(dt.timezone.utc)
    if dt.timedelta(0) < left <= MAX_WAIT:
        log(f"Waiting until {when} UTC, when the Short goes live...")
        time.sleep(left.total_seconds() + 60)


def cover(meta: dict, folder: str) -> None:
    """Set the cover again now that YouTube has surely finished processing the Short."""
    path = os.path.join(folder, meta.get("cover") or "")
    if meta.get("cover") and meta.get("video_id") and os.path.exists(path):
        youtube.set_cover(youtube.service(meta.get("token_env") or "YT_REFRESH_TOKEN"), meta["video_id"], path, minutes=3)


def comment(meta: dict) -> None:
    question, vid = (meta.get("question") or "").strip(), meta.get("video_id")
    if not question or not vid:
        log("No question or no video: nothing to comment.")
        return
    token_env = meta.get("token_env") or "YT_REFRESH_TOKEN"
    if "https://www.googleapis.com/auth/youtube.force-ssl" not in youtube.granted_scopes(token_env):
        log("Comment skipped: the YouTube token does not have the permission to comment yet.")
        return
    yt = youtube.service(token_env)
    for attempt in range(4):
        try:
            cid = youtube.comment(yt, vid, question)
            log(f"Comment posted under https://youtube.com/shorts/{vid}: {question} ({cid})")
            return
        except Exception as exc:
            log(f"  comment attempt {attempt + 1} failed: {str(exc)[:200]}")
            time.sleep(120)
    log("Comment not posted (YouTube kept refusing); the video itself is fine.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["wait", "comment"])
    ap.add_argument("--meta", default="output/ig.json")
    args = ap.parse_args()
    meta = json.loads(open(args.meta, encoding="utf-8").read())
    if args.step == "wait":
        wait(meta)
    else:
        try:
            cover(meta, os.path.dirname(os.path.abspath(args.meta)))
        except Exception as exc:
            log(f"  cover step skipped: {str(exc)[:160]}")
        comment(meta)
