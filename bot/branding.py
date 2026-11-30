"""Change the YouTube channel banner (and optionally the description) through the API.

The profile picture cannot be changed through any YouTube or Instagram API: that one is set by hand.

  python -m bot.branding --banner assets/brand/banner_world_explained.png [--description-file FILE]
"""
import argparse

from googleapiclient.http import MediaFileUpload

from . import youtube
from .util import log


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--banner", required=True)
    ap.add_argument("--description-file", default="")
    args = ap.parse_args()
    yt = youtube.service()
    up = yt.channelBanners().insert(media_body=MediaFileUpload(args.banner, mimetype="image/png")).execute()
    url = up["url"]
    log("Banner uploaded")
    ch = yt.channels().list(part="brandingSettings", mine=True).execute()["items"][0]
    branding = ch.get("brandingSettings", {})
    branding.setdefault("image", {})["bannerExternalUrl"] = url
    if args.description_file:
        with open(args.description_file, encoding="utf-8") as fh:
            branding.setdefault("channel", {})["description"] = fh.read().strip()
    # brandingSettings is replaced as a whole, so everything already there (title, keywords...) is sent back
    yt.channels().update(part="brandingSettings", body={"id": ch["id"], "brandingSettings": branding}).execute()
    log("Channel banner" + (" and description" if args.description_file else "") + " updated.")


if __name__ == "__main__":
    main()
