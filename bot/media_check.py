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


def parallax_test() -> None:
    """A real photo through the 3D-photo step; frames side by side in media_check/parallax_tiles.jpg."""
    import subprocess
    import time
    from . import depth3d
    used = set()
    for q in ("Atlantic puffin", "Wembley Stadium", "flamingo"):
        photo = f"media_check/p_{q.split()[0].lower()}.jpg"
        if not media.commons_media(q, photo, used):
            continue
        t = time.time()
        clip = depth3d.make_clip(photo, photo.replace(".jpg", "_3d.mp4"), seed=1)
        print(f"3D photo {q}: {'ok' if clip else 'FAILED'} in {time.time() - t:.0f} s", flush=True)
        if clip:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", photo.replace(".jpg", "_3d.mp4"), "-vf",
                            "select='eq(n\\,0)+eq(n\\,60)+eq(n\\,120)',scale=360:-1,tile=3x1", "-frames:v", "1",
                            photo.replace(".jpg", "_tiles.jpg")], check=False)


if __name__ == "__main__":
    parallax_test() if "--3d" in sys.argv else main()
