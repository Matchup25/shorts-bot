"""Manual check of the free picture archives used by World Explained (no AI is used).

  python -m bot.media_check "Atlantic puffin" "1930 FIFA World Cup"
Files go to media_check/ (kept as a download by media-check.yml).
"""
import os
import sys

from . import media

QUERIES = ["Atlantic puffin", "1930 FIFA World Cup", "Wembley Stadium", "flamingo", "Harald Bluetooth runestone",
           "football match crowd", "Lionel Messi", "Diego Maradona"]


def main() -> None:
    queries = sys.argv[1:] or QUERIES
    os.makedirs("media_check", exist_ok=True)
    used = set()
    for i, q in enumerate(queries):
        for name, ext, fn in [
            ("Wikimedia photo", ".jpg", lambda p: media.commons_media(q, p, used)),
            ("Wikimedia clip", ".mp4", lambda p: media.commons_media(q, p, used, video=True)),
            ("iNaturalist", ".jpg", lambda p: media.inaturalist_photo(q, p, used)),
            ("Openverse", ".jpg", lambda p: media.openverse_photo(q, p, used)),
        ]:
            path = f"media_check/{i:02d}_{name.replace(' ', '_')}{ext}"
            r = fn(path)
            print(f"{q[:32]:32} | {name:15} | " + (f"{r['credit']}  {r.get('link', '')}" if r else "nothing"),
                  flush=True)


if __name__ == "__main__":
    main()
