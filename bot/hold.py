"""Takes a video that is waiting for its time off the calendar: it stays on the channel as private (nothing is deleted) and its
time is free again, so the next run makes another one.   python -m bot.hold VIDEO_ID "why"
"""
import json
import sys

from . import youtube
from .curiosity import HISTORY, load_history
from .util import log


def main() -> None:
    vid, why = sys.argv[1].strip(), " ".join(sys.argv[2:])
    yt = youtube.service()
    items = yt.videos().list(part="status,snippet", id=vid).execute().get("items", [])
    if not items:
        sys.exit("No such video on the channel.")
    old = items[0]["status"]
    keep = {k: old[k] for k in ("license", "embeddable", "publicStatsViewable", "selfDeclaredMadeForKids", "containsSyntheticMedia") if k in old}
    # YouTube keeps the planned time while a video stays private: a moment as "unlisted" (only with the link) clears it
    for privacy in ("unlisted", "private"):
        yt.videos().update(part="status", body={"id": vid, "status": {**keep, "privacyStatus": privacy}}).execute()
    now = yt.videos().list(part="status", id=vid).execute()["items"][0]["status"]
    log(f"{items[0]['snippet']['title']}: {now['privacyStatus']}, scheduled: {now.get('publishAt', 'no')}")
    if now["privacyStatus"] != "private" or now.get("publishAt"):
        sys.exit("The video is still scheduled.")
    history = load_history()
    for h in history:
        if h.get("video_id") == vid:
            h.update({"held_id": vid, "held": why, "video_id": None, "slot": None, "publish_at": None})
    HISTORY.write_text(json.dumps(history, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
