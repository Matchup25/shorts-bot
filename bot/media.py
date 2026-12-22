"""Agent 5b – the picture editor: finds a real clip or a beautiful image for every scene.

Order of preference (all free):
  1. Stock VIDEO clips from Pixabay (PIXABAY_API_KEY) or Pexels (PEXELS_API_KEY)
  2. NASA image library for space stories (no key needed, public domain)
  3. With extra=True (World Explained): real photos and clips on the exact subject from Wikimedia Commons,
     iNaturalist (animals, plants) and Openverse (museums, archives, Flickr). Only licences that allow commercial
     use and edits (CC0, public domain, CC BY, CC BY-SA); never close-up faces (no photos of identifiable people:
     a licence covers the photo, not the right to one's own image). Author and licence go in the description.
  4. AI image from Cloudflare Workers AI / FLUX (needs CF_ACCOUNT_ID + CF_API_TOKEN)
  5. Stock photo from Pixabay / Pexels, then NASA for any topic
  6. A plain designed background (never fails)
"""
import base64
import io
import os
import random
import re
import subprocess

import requests
from PIL import Image, ImageDraw, ImageFilter

from .util import log

UA = {"User-Agent": "ShortsNewsBot/1.0 (https://github.com/Matchup25/shorts-bot)"}
AI_STYLE = (", cinematic photograph, dramatic warm golden lighting, rich saturated colours, shallow depth of field, "
            "vertical 9:16 composition, highly detailed, no text, no letters, no watermark, no logos")
# explainer channel (RerumFabrica): stylised 3D "How It's Made" look
EXPLAINER_STYLE = (", stylised 3D animation still like a high-end 'How It's Made' explainer, Pixar-quality render, "
                   "the main object large, centred and instantly recognisable, realistic materials true to the real "
                   "object, clean cutaway or close-up view, crisp soft studio lighting, subtle depth of field, "
                   "vertical 9:16 composition, absolutely no text, no letters, no numbers, no labels, no watermark, "
                   "no logos")
# World Explained (Dec 14 2026): one consistent, moody cinematic look for every AI picture
CINEMATIC_STYLE = (", cinematic film still, moody atmospheric lighting, volumetric light, deep shadows, rich teal "
                   "and amber colour grade, subtle film grain, shallow depth of field, the subject large in the centre "
                   "of a vertical composition, highly detailed, photorealistic, no text, no letters, no watermark, "
                   "no logos")
# for real news events: clearly an illustration, never a fake "photo" of what happened
AI_STYLE_EDITORIAL = (", symbolic editorial illustration, painterly digital art, not photorealistic, "
                      "no recognisable people, no text, no letters, no watermark, no logos")
ORIENTATION = {"value": "portrait"}  # set to "landscape" by the weekly show


def _get(url, **kw):
    kw.setdefault("timeout", 30)
    headers = {**UA, **kw.pop("headers", {})}
    return requests.get(url, headers=headers, **kw)


def _save_image(data: bytes, path: str) -> dict:
    img = Image.open(io.BytesIO(data)).convert("RGB")
    if max(img.size) > 2400:
        img.thumbnail((2400, 2400), Image.LANCZOS)
    img.save(path, quality=92)
    return {"width": img.width, "height": img.height}


# ------------------------------------------------------------------ sources
def _prepare_video(raw: str, path: str) -> dict | None:
    """Crop any clip to a sharp vertical 1080x1920, 14 s max, no sound (fast to animate)."""
    w, h = (1920, 1080) if ORIENTATION["value"] == "landscape" else (1080, 1920)
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps=30"
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-t", "14", "-vf", vf, "-an",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", path],
                       check=True, timeout=300)
        os.remove(raw)
        return {"width": w, "height": h}
    except Exception as exc:
        log(f"    could not prepare clip: {exc}")
        return None


PLACE_WORDS = {"city", "cityscape", "skyline", "downtown", "skyscraper", "skyscrapers", "street", "streets",
               "building", "buildings", "tower", "landmark", "town", "metropolis", "urban", "aerial",
               "flag", "flags", "national", "nation", "country", "parliament", "capital"}
STRICT = {"value": False}  # weekly show: a clip must match at least two search words


def _acceptable(tags: set, words: set, place_words: set | None) -> bool:
    """Reject clips unrelated to the search, and city shots of a different place than the story."""
    if words and not (words & tags):
        return False
    if STRICT["value"] and len(words) >= 2 and len(words & tags) < 2:
        return False
    if place_words is not None and (tags & PLACE_WORDS) and not (tags & place_words):
        return False
    return True


def pixabay_video(query: str, path: str, used: set, place_words: set | None = None) -> dict | None:
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key or not query:
        return None
    try:
        res = _get("https://pixabay.com/api/videos/",
                   params={"key": key, "q": query[:100], "safesearch": "true", "per_page": 20}).json()
    except Exception as exc:
        log(f"    Pixabay video search failed: {exc}")
        return None
    words = {w for w in query.lower().split() if len(w) > 2}

    def relevance(hit):  # how many search words appear in the clip's tags
        tags = set(str(hit.get("tags", "")).lower().replace(",", " ").split())
        return len(words & tags)

    hits = sorted(res.get("hits", []), key=relevance, reverse=True)
    for hit in hits:
        if ("pb", hit["id"]) in used or hit.get("duration", 0) < 4:
            continue
        tags = set(str(hit.get("tags", "")).lower().replace(",", " ").split())
        if not _acceptable(tags, words, place_words):
            continue
        files = [f for f in (hit.get("videos") or {}).values() if f.get("url") and f.get("height", 0) >= 1080]
        if not files:
            continue
        best = min(files, key=lambda f: f.get("size") or 10**12)  # smallest file that is still full HD
        raw = path + ".raw.mp4"
        try:
            with open(raw, "wb") as fh:
                fh.write(_get(best["url"], timeout=180).content)
        except Exception:
            continue
        dims = _prepare_video(raw, path)
        if not dims:
            continue
        used.add(("pb", hit["id"]))
        who = hit.get("user", "")
        return {"type": "video", **dims, "credit": f"Video: {who} / Pixabay" if who else "Video: Pixabay"}
    return None


def pixabay_photo(query: str, path: str, used: set, place_words: set | None = None) -> dict | None:
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key or not query:
        return None
    try:
        orient = "horizontal" if ORIENTATION["value"] == "landscape" else "vertical"
        res = _get("https://pixabay.com/api/", params={"key": key, "q": query[:100], "image_type": "photo",
                                                       "orientation": orient, "safesearch": "true",
                                                       "per_page": 10}).json()
        words = {w for w in query.lower().split() if len(w) > 2}
        for hit in res.get("hits", []):
            if ("pbi", hit["id"]) in used:
                continue
            tags = set(str(hit.get("tags", "")).lower().replace(",", " ").split())
            if not _acceptable(tags, words, place_words):
                continue
            dims = _save_image(_get(hit["largeImageURL"]).content, path)
            used.add(("pbi", hit["id"]))
            return {"type": "image", **dims, "credit": f"Photo: {hit.get('user', '')} / Pixabay"}
    except Exception as exc:
        log(f"    Pixabay photo failed: {exc}")
    return None


def pexels_video(query: str, path: str, used: set) -> dict | None:
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key or not query:
        return None
    for orientation in ("landscape" if ORIENTATION["value"] == "landscape" else "portrait", None):
        params = {"query": query, "per_page": 15, "size": "medium"}
        if orientation:
            params["orientation"] = orientation
        try:
            items = _get("https://api.pexels.com/videos/search", headers={"Authorization": key}, params=params).json()
        except Exception as exc:
            log(f"    Pexels video search failed: {exc}")
            return None
        for video in items.get("videos", []):
            if video["id"] in used or video.get("duration", 0) < 4:
                continue
            files = [f for f in video.get("video_files", [])
                     if f.get("file_type") == "video/mp4" and f.get("height") and 720 <= max(f["width"], f["height"]) <= 2160]
            if not files:
                continue
            best = min(files, key=lambda f: abs(max(f["width"], f["height"]) - 1920))
            raw = path + ".raw.mp4"
            try:
                with open(raw, "wb") as fh:
                    fh.write(_get(best["link"], timeout=180).content)
            except Exception:
                continue
            dims = _prepare_video(raw, path)
            if not dims:
                continue
            used.add(video["id"])
            who = (video.get("user") or {}).get("name", "")
            return {"type": "video", **dims, "credit": f"Video: {who} / Pexels" if who else "Video: Pexels"}
    return None


def pexels_photo(query: str, path: str, used: set) -> dict | None:
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key or not query:
        return None
    try:
        items = _get("https://api.pexels.com/v1/search", headers={"Authorization": key},
                     params={"query": query, "per_page": 10,
                             "orientation": "landscape" if ORIENTATION["value"] == "landscape" else "portrait"}).json()
        for photo in items.get("photos", []):
            if photo["id"] in used:
                continue
            dims = _save_image(_get(photo["src"]["large2x"]).content, path)
            used.add(photo["id"])
            return {"type": "image", **dims, "credit": f"Photo: {photo.get('photographer', '')} / Pexels"}
    except Exception as exc:
        log(f"    Pexels photo failed: {exc}")
    return None


BAD_WORDS = ("chart", "graph", "diagram", "plot", "spectrum", "light curve", "map", "logo", "poster", "infographic",
             "comparison", "conference", "briefing", "portrait", "ceremony", "meeting", "award", "panel", "model",
             "schematic", "data", "table", "slide", "illustration of the", "artist's concept of the instrument")


def _look_score(img: Image.Image) -> float:
    """How good a picture looks as a full-screen background: colourful, bright enough, not mostly black."""
    import numpy as np
    a = np.asarray(img.convert("RGB").resize((64, 64)), dtype=np.float32) / 255
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    rg, yb = r - g, 0.5 * (r + g) - b
    colour = float(np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2))
    lit = float((a.max(axis=2) > 0.18).mean())
    bright = float(a.mean())
    return colour * 3 + lit * 1.2 + min(bright, 0.45)


def nasa_image(query: str, path: str, used: set, min_score: float = 0.75) -> dict | None:
    """Best-looking NASA picture for the query (public domain, no key needed)."""
    if not query:
        return None
    try:
        res = _get("https://images-api.nasa.gov/search",
                   params={"q": query, "media_type": "image", "page_size": 40}).json()
        candidates = []
        for item in res.get("collection", {}).get("items", []):
            meta = (item.get("data") or [{}])[0]
            nasa_id = meta.get("nasa_id")
            text = (meta.get("title", "") + " " + " ".join(meta.get("keywords", []) or [])).lower()
            thumb = next((l.get("href") for l in item.get("links", []) if l.get("render") == "image"), None)
            if not nasa_id or nasa_id in used or not thumb or any(w in text for w in BAD_WORDS):
                continue
            candidates.append((nasa_id, meta, thumb))
            if len(candidates) >= 12:
                break
        scored = []
        for nasa_id, meta, thumb in candidates:
            try:
                img = Image.open(io.BytesIO(_get(thumb.replace("http://", "https://")).content))
                scored.append((_look_score(img), nasa_id, meta))
            except Exception:
                continue
        scored.sort(key=lambda x: x[0], reverse=True)
        for score, nasa_id, meta in scored[:4]:
            if score < min_score:
                break
            assets = _get(f"https://images-api.nasa.gov/asset/{nasa_id}").json()
            hrefs = [a["href"] for a in assets.get("collection", {}).get("items", [])]
            pick = next((h for h in hrefs if "~large" in h and h.lower().endswith(".jpg")), None) or \
                next((h for h in hrefs if "~orig" in h and h.lower().endswith(".jpg")), None)
            if not pick:
                continue
            dims = _save_image(_get(pick.replace("http://", "https://"), timeout=90).content, path)
            if max(dims["width"], dims["height"]) < 900:
                continue
            used.add(nasa_id)
            center = meta.get("center") or ""
            log(f"    NASA pick: {meta.get('title', '')[:60]} (score {score:.2f})")
            return {"type": "image", **dims, "credit": f"Image: NASA{' ' + center if center else ''}"}
    except Exception as exc:
        log(f"    NASA search failed: {exc}")
    return None


# ------------------------------------------------------------------ free archives (World Explained)
OK_LICENCE = re.compile(r"^(cc0|cc[ -]?zero|public domain|pd\b|pdm|cc[ -]by(-sa)?(\s*[\d.]+)?|by(-sa)?)$", re.I)
PERSON_WORDS = ("portrait", "headshot", "selfie", "mugshot", "footballer", "player", "president", "minister",
                "politician", "actor", "actress", "singer", "celebrity", "posing", "face of")
NOT_A_PHOTO = ("map", "diagram", "chart", "graph", "logo", "coat of arms", "flag of", "infographic", "scan of",
               "page ", "document", "signature", "icon", "screenshot", "poster", "stamp")


def _plain_text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def _no_close_faces(path: str) -> bool:
    """False when a face fills a noticeable part of the picture (an identifiable person); crowds are fine."""
    try:
        import cv2
        cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    except (ImportError, AttributeError):
        return True
    img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return False
    h, w = img.shape
    if max(h, w) > 900:
        f = 900 / max(h, w)
        img = cv2.resize(img, (int(w * f), int(h * f)))
    faces = cascade.detectMultiScale(img, scaleFactor=1.1, minNeighbors=6, minSize=(24, 24))
    area = img.shape[0] * img.shape[1]
    return not any(fw * fh > 0.004 * area for (_x, _y, fw, fh) in faces)


def _relevant(text: str, words: set) -> bool:
    """Most search words appear in the file's title/description/categories, and it is not a portrait or a map."""
    text = text.lower()
    need = min(2, len(words))
    return sum(w in text for w in words) >= need and not any(w in text for w in PERSON_WORDS + NOT_A_PHOTO)


_HUMAN: dict = {}


def _humans(qids: list) -> bool:
    """True if any of these Wikidata items is a human being (instance of Q5)."""
    qids = [q for q in qids if q]
    if not qids:
        return False
    key = ",".join(sorted(qids))
    if key not in _HUMAN:
        try:
            ents = _get("https://www.wikidata.org/w/api.php", params={
                "action": "wbgetentities", "ids": "|".join(qids[:20]), "props": "claims", "format": "json"}).json()
            _HUMAN[key] = any(c.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id") == "Q5"
                              for e in ents.get("entities", {}).values()
                              for c in (e.get("claims") or {}).get("P31", []))
        except Exception:
            _HUMAN[key] = False
    return _HUMAN[key]


def is_person(name: str) -> bool:
    """The subject itself is a person (e.g. 'Diego Maradona'): then no archive photos at all."""
    try:
        hits = _get("https://www.wikidata.org/w/api.php", params={
            "action": "wbsearchentities", "search": name, "language": "en", "limit": 1, "format": "json"}
        ).json().get("search", [])
        return bool(hits) and _humans([hits[0]["id"]])
    except Exception:
        return False


def _depicts_person(page_id) -> bool:
    """Commons structured data: does the file depict a person (P180 -> a human)?"""
    try:
        ent = _get("https://commons.wikimedia.org/w/api.php", params={
            "action": "wbgetentities", "ids": f"M{page_id}", "props": "claims", "format": "json"}
        ).json().get("entities", {}).get(f"M{page_id}", {})
        statements = ent.get("statements") or ent.get("claims") or {}
        qids = [c.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id")
                for c in statements.get("P180", [])]
        return _humans(qids)
    except Exception:
        return False


def _keep_photo(data: bytes, path: str, check_faces: bool = True) -> dict | None:
    dims = _save_image(data, path)
    if min(dims["width"], dims["height"]) < 640 or (check_faces and not _no_close_faces(path)):
        os.remove(path)
        return None
    return dims


def commons_media(query: str, path: str, used: set, video: bool = False) -> dict | None:
    """Wikimedia Commons: free photos (or clips) on the exact subject, e.g. a 1930 World Cup match."""
    if not query or is_person(query):
        return None
    words = {w for w in query.lower().split() if len(w) > 3}
    try:
        res = _get("https://commons.wikimedia.org/w/api.php", params={
            "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 20,
            "gsrsearch": f"{query} filetype:{'video' if video else 'bitmap'}",
            "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1600}).json()
        pages = sorted((res.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
        for page in pages:
            info = (page.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata") or {}
            licence = _plain_text((meta.get("LicenseShortName") or {}).get("value", ""))
            title = page.get("title", "")
            text = " ".join([title, _plain_text((meta.get("ImageDescription") or {}).get("value", "")),
                             (meta.get("Categories") or {}).get("value", "")])
            if (("wmc", title) in used or not OK_LICENCE.match(licence) or not _relevant(text, words)
                    or min(info.get("width", 0), info.get("height", 0)) < 640):
                continue
            author = _plain_text((meta.get("Artist") or {}).get("value", ""))[:60] or "Wikimedia Commons contributor"
            origin = (author + " " + _plain_text((meta.get("Credit") or {}).get("value", ""))).lower()
            if "youtube" in origin or "broadcast" in origin or _depicts_person(page.get("pageid")):
                continue   # TV footage re-uploaded under a "free" licence, or a picture of a person
            link = info.get("descriptionurl") or ""
            if video:
                if info.get("size", 0) > 80_000_000 or float(info.get("duration") or 0) > 900:
                    continue
                raw = path + ".src"
                with open(raw, "wb") as fh:
                    fh.write(_get(info["url"], timeout=120).content)
                frame = path + ".jpg"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "2", "-i", raw, "-frames:v", "1", frame],
                               check=False, timeout=60)
                if not os.path.exists(frame) or not _no_close_faces(frame):
                    for f in (raw, frame):
                        if os.path.exists(f):
                            os.remove(f)
                    continue
                os.remove(frame)
                dims = _prepare_video(raw, path)
                if not dims:
                    continue
                used.add(("wmc", title))
                return {"type": "video", **dims, "credit": f"Clip: {author}, {licence}, Wikimedia Commons",
                        "link": link}
            dims = _keep_photo(_get(info.get("thumburl") or info["url"], timeout=60).content, path)
            if not dims:
                continue
            used.add(("wmc", title))
            return {"type": "image", **dims, "credit": f"Photo: {author}, {licence}, Wikimedia Commons",
                    "link": link}
    except Exception as exc:
        log(f"    Wikimedia Commons failed: {exc}")
    return None


def inaturalist_photo(query: str, path: str, used: set) -> dict | None:
    """iNaturalist: real photos of the animal or plant named in the query (research-grade observations)."""
    words = {w for w in query.lower().split() if len(w) > 3}
    if not words:
        return None
    try:
        taxa = _get("https://api.inaturalist.org/v1/taxa/autocomplete",
                    params={"q": query, "per_page": 3}).json().get("results", [])
        taxon = next((t for t in taxa if any(w in f"{t.get('preferred_common_name', '')} {t.get('name', '')}".lower()
                                             for w in words) and t.get("name") != "Homo sapiens"), None)
        if not taxon:
            return None
        obs = _get("https://api.inaturalist.org/v1/observations", params={
            "taxon_id": taxon["id"], "photo_license": "cc0,cc-by,cc-by-sa", "quality_grade": "research",
            "order_by": "votes", "per_page": 15, "photos": "true"}).json().get("results", [])
        for o in obs:
            for ph in o.get("photos", [])[:2]:
                if ("inat", ph.get("id")) in used or (ph.get("license_code") or "") not in {"cc0", "cc-by", "cc-by-sa"}:
                    continue
                url = (ph.get("url") or "").replace("/square.", "/large.")
                dims = _keep_photo(_get(url, timeout=60).content, path, check_faces=False) if url else None
                if not dims:
                    continue
                used.add(("inat", ph.get("id")))
                who = (ph.get("attribution") or "iNaturalist observer").replace("(c) ", "© ")
                return {"type": "image", **dims, "credit": f"Photo: {who}, iNaturalist",
                        "link": f"https://www.inaturalist.org/photos/{ph.get('id')}"}
    except Exception as exc:
        log(f"    iNaturalist failed: {exc}")
    return None


def openverse_photo(query: str, path: str, used: set) -> dict | None:
    """Openverse: openly licensed photos from museums, archives and Flickr."""
    if not query or is_person(query):
        return None
    words = {w for w in query.lower().split() if len(w) > 3}
    try:
        r0 = _get("https://api.openverse.org/v1/images/", params={
            "q": query, "license": "cc0,pdm,by,by-sa", "size": "large", "mature": "false", "page_size": 20})
        if not r0.ok or "json" not in r0.headers.get("content-type", ""):
            return None   # Openverse sometimes refuses anonymous searches: the other archives take over
        res = r0.json()
        for r in res.get("results", []):
            text = f"{r.get('title', '')} {' '.join(t.get('name', '') for t in r.get('tags') or [])}"
            if ("ov", r.get("id")) in used or not OK_LICENCE.match(str(r.get("license", ""))) \
                    or not _relevant(text, words):
                continue
            curid = re.search(r"curid=(\d+)", r.get("foreign_landing_url") or "")
            if curid and _depicts_person(curid.group(1)):
                continue
            dims = _keep_photo(_get(r["url"], timeout=60).content, path)
            if not dims:
                continue
            used.add(("ov", r.get("id")))
            licence = f"CC {str(r.get('license')).upper()} {r.get('license_version') or ''}".strip()
            if r.get("license") in {"cc0", "pdm"}:
                licence = "public domain" if r.get("license") == "pdm" else "CC0"
            return {"type": "image", **dims,
                    "credit": f"Photo: {r.get('creator') or 'unknown author'}, {licence}, via {r.get('source', 'Openverse')}",
                    "link": r.get("foreign_landing_url") or ""}
    except Exception as exc:
        log(f"    Openverse failed: {exc}")
    return None


def _clean_secret(value: str) -> str:
    """Secrets pasted with extra lines or words (e.g. 'Bearer xyz'): keep the part that looks like a key."""
    parts = [p.strip('"\'\\,;') for p in value.split()]
    parts = [p for p in parts if p and p.lower() not in {"bearer", "authorization:", "curl", "-h"}]
    keyish = [p for p in parts if re.fullmatch(r"[A-Za-z0-9_\-]{20,}", p)]
    if len(parts) > 1:
        log(f"    note: a Cloudflare secret contains {len(parts)} pieces of text; using the one that looks like a key")
    return (keyish or parts or [""])[0]


def ai_image(prompt: str, path: str, style: str = AI_STYLE) -> dict | None:
    account = _clean_secret(os.environ.get("CF_ACCOUNT_ID", ""))
    token = _clean_secret(os.environ.get("CF_API_TOKEN", ""))
    if not (account and token and prompt):
        return None
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    try:
        resp = requests.post(url, headers={"Authorization": f"Bearer {token}"},
                             json={"prompt": prompt + style, "steps": 8},
                             timeout=120)
        data = resp.json()
        b64 = (data.get("result") or {}).get("image")
        if not b64:
            log(f"    AI image refused: {str(data)[:160]}")
            return None
        dims = _save_image(base64.b64decode(b64), path)
        return {"type": "image", **dims, "credit": "AI-generated illustration"}
    except Exception as exc:
        log(f"    AI image failed: {exc}")
        return None


def plain_background(path: str, seed: int) -> dict:
    rnd = random.Random(seed)
    img = Image.new("RGB", (1080, 1920), (12, 12, 20))
    glow = Image.new("RGB", (1080, 1920), (0, 0, 0))
    d = ImageDraw.Draw(glow)
    for _ in range(3):
        x, y, r = rnd.randint(0, 1080), rnd.randint(200, 1700), rnd.randint(300, 600)
        d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.choice([(70, 50, 160), (20, 90, 140), (140, 40, 90)]))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(180)), 0.8)
    img.save(path, quality=92)
    return {"type": "image", "width": 1080, "height": 1920, "credit": ""}


# ------------------------------------------------------------------ main entry
def _media_score(path: str, media: dict) -> float:
    """How eye-catching a candidate is for the very first second (moving footage gets a bonus)."""
    try:
        if media.get("type") == "video":
            frame = path + ".frame.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", path, "-frames:v", "1", frame],
                           check=False, timeout=60)
            score = _look_score(Image.open(frame)) + 0.35
            os.remove(frame)
            return score
        return _look_score(Image.open(path))
    except Exception:
        return 0.0


STOCK_VIDEO = {"Pixabay video", "Pexels video", "Coverr video"}


def _thumb(path: str, media: dict) -> bytes | None:
    """A small JPEG still of a candidate, for the AI picture check."""
    try:
        if media.get("type") == "video":
            frame = path + ".t.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1.2", "-i", path, "-frames:v", "1", frame],
                           check=False, timeout=60)
            img = Image.open(frame).convert("RGB")
            os.remove(frame)
        else:
            img = Image.open(path).convert("RGB")
        img.thumbnail((360, 640))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=78)
        return buf.getvalue()
    except Exception:
        return None


def gather(script: dict, run_dir: str, prefix: str = "scene", used: set | None = None,
           editorial: bool = False, place: dict | None = None, allow_plain: bool = True,
           second: bool = False, look3d: bool = False, extra: bool = False,
           motion3d: bool = False, best_first: bool = False,
           vet=None, ai_first: bool = False, ai_style: str | None = None, map_fallback: dict | None = None) -> list:
    """Return one media description per scene; files are saved in run_dir.
    With second=True each scene also gets up to two more, different stock clips ("alt", "alt2") when found,
    so the animation can cut to a new shot about every 2 seconds.
    motion3d=True turns photos into moving "3D photo" clips (bot/depth3d.py).
    best_first=True: for the opening scene up to three candidates are found and the most eye-catching wins.

    Documentary mode (Dec 14 2026):
    vet=brain.pick_visuals: up to three candidates per scene are found, an AI looks at a still of each and keeps
      only those that really show what the narration says (the second one that fits becomes the second shot).
      When none fits: a map of map_fallback (the story's place), else a clearly-illustrative AI picture, else the
      first candidate. The script's scene is changed to a map scene in the first case.
    ai_first=True: an AI picture in ai_style (cinematic) is made first for every scene (World Explained)."""
    used = used if used is not None else set()
    style = AI_STYLE_EDITORIAL if editorial else AI_STYLE
    place_words = None
    if place is not None:
        label = f"{place.get('label', '')} {place.get('country', '')}".lower().replace(",", " ")
        place_words = {w for w in label.split() if len(w) > 2}
    out = []
    pending = {}   # documentary mode: scene index -> candidates waiting for the AI picture check
    space = script["category"] in {"space", "science"}

    def finish(i: int, media: dict | None, vis: dict, base: str, alts_done: bool = False):
        """Turn photos into moving shots, find more shots, set the file paths (or None: globe card)."""
        footage = vis.get("footage") or vis.get("query") or ""
        if media and motion3d and media.get("type") == "image" and media.get("credit"):
            from . import depth3d
            w, h = (1920, 1080) if ORIENTATION["value"] == "landscape" else (1080, 1920)
            clip = depth3d.make_clip(base + ".jpg", base + ".mp4", seconds=8, size=(w, h), seed=i)
            if clip:
                media = {**media, **clip, "photo3d": True}
                log(f"  scene {i + 1}: photo turned into a moving 3D shot")
        if not media and not allow_plain:
            log(f"  scene {i + 1}: nothing suitable, the globe card is used instead")
            return None
        if not media:
            log(f"  scene {i + 1}: plain background")
            media = plain_background(base + ".jpg", i)
        ext = ".mp4" if media["type"] == "video" else ".jpg"
        media["src"] = f"run/{prefix}{i + 1}{ext}"
        if alts_done:
            return media
        if second and look3d and media.get("type") == "image" and vis.get("ai_prompt2"):
            alt = ai_image(vis["ai_prompt2"], base + "b.jpg", EXPLAINER_STYLE)
            if alt:
                alt["src"] = f"run/{prefix}{i + 1}b.jpg"
                media["alt"] = alt
                log(f"  scene {i + 1}: second 3D view made")
        elif second and any(k in media.get("credit", "") for k in ("Pixabay", "Pexels")):  # stock clip: more shots
            alt_q = vis.get("footage2") or footage
            for key, suffix in (("alt", "b"), ("alt2", "c")):
                path = base + suffix + ".mp4"
                alt = (pixabay_video(alt_q, path, used, place_words) or pexels_video(alt_q, path, used)
                       or (pixabay_video(footage, path, used, place_words) if alt_q != footage else None)
                       or (pexels_video(footage, path, used) if alt_q != footage else None))
                if not alt:
                    break
                alt["src"] = f"run/{prefix}{i + 1}{suffix}.mp4"
                media[key] = alt
                log(f"  scene {i + 1}: {'second' if key == 'alt' else 'third'} shot found")
        return media

    for i, sc in enumerate(script["scenes"]):
        vis = sc["visual"]
        footage = vis.get("footage") or vis.get("query") or ""
        prompt = vis.get("ai_prompt") or ""
        nasa_q = vis.get("nasa") or (footage if space else "")
        if vis.get("kind") == "map":
            out.append(None)
            continue
        base = os.path.join(run_dir, f"{prefix}{i + 1}")
        if ai_first and prompt:   # World Explained: one cinematic AI picture per scene, real archives as a fallback
            media = ai_image(prompt, base + ".jpg", ai_style or CINEMATIC_STYLE)
            if media:
                log(f"  scene {i + 1}: AI picture (cinematic)")
                out.append(finish(i, media, vis, base, alts_done=True))
                continue
        steps = []
        if space and nasa_q:
            steps.append(("NASA", lambda: nasa_image(nasa_q, base + ".jpg", used)))
        if look3d:  # explainer channel: every scene is a 3D-style render; stock footage only as a fallback
            steps.append(("3D image", lambda: ai_image(prompt, base + ".jpg", EXPLAINER_STYLE)))
        elif editorial:  # weekly show: a symbolic illustration beats a loosely related stock clip
            steps.append(("AI image", lambda: ai_image(prompt, base + ".jpg", style)))
        from . import sources   # more free, lawful archives (Dec 14 2026), see bot/sources.py
        stock = [
            ("Pixabay video", lambda: pixabay_video(footage, base + ".mp4", used, place_words)),
            ("Pexels video", lambda: pexels_video(footage, base + ".mp4", used)),
            ("Coverr video", lambda: sources.coverr_video(footage, base + ".mp4", used)),
        ]
        if extra:  # the exact subject from free archives, before any AI picture
            subject = vis.get("subject") or footage
            cat = script["category"]
            history = cat in {"explained", "culture"}
            archives = [("Wikimedia clip", lambda: commons_media(subject, base + ".mp4", used, video=True)),
                        ("DVIDS video", lambda: sources.dvids(subject, base + ".mp4", used, video=True))]
            if space or vis.get("nasa"):
                archives.append(("NASA video", lambda: sources.nasa_video(nasa_q or subject, base + ".mp4", used)))
            if history:
                archives += [("Internet Archive film", lambda: sources.archive_film(subject, base + ".mp4", used)),
                             ("Europeana video", lambda: sources.europeana(subject, base + ".mp4", used, video=True))]
            archives += [("iNaturalist photo", lambda: inaturalist_photo(subject, base + ".jpg", used)),
                         ("Wikimedia photo", lambda: commons_media(subject, base + ".jpg", used))]
            if history or cat in {"science", "nature"}:
                archives += [("Europeana photo", lambda: sources.europeana(subject, base + ".jpg", used)),
                             ("Smithsonian photo", lambda: sources.smithsonian_photo(subject, base + ".jpg", used))]
            archives += [("DVIDS photo", lambda: sources.dvids(subject, base + ".jpg", used, video=False)),
                         ("Openverse photo", lambda: openverse_photo(subject, base + ".jpg", used))]
            # World Explained: the exact subject first; news: footage of the moment first
            steps += (archives + stock) if cat == "explained" else (stock + archives)
        else:
            steps += stock
        steps += [
            ("AI image", lambda: None if editorial else ai_image(prompt, base + ".jpg", style)),
            ("Pixabay photo", lambda: pixabay_photo(footage, base + ".jpg", used, place_words)),
            ("Pexels photo", lambda: pexels_photo(footage, base + ".jpg", used)),
        ]
        if space:  # NASA pictures only make sense for space and science stories
            steps.append(("NASA", lambda: nasa_image(nasa_q or footage, base + ".jpg", used, min_score=0.6)))
        if vet is not None and not look3d:
            # documentary mode: collect up to three real candidates, the AI picks after all scenes are collected
            cands = []
            stock_found = 0
            for name, step in steps:
                if "AI" in name or "3D" in name:
                    continue
                if name in STOCK_VIDEO and stock_found >= 2:
                    continue   # at most two generic stock clips: leave room for the exact subject
                try:
                    m = step()
                except Exception as exc:
                    log(f"    {name} failed: {str(exc)[:80]}")
                    m = None
                if not m:
                    continue
                ext = ".mp4" if m["type"] == "video" else ".jpg"
                cand = f"{base}.c{len(cands)}{ext}"
                os.replace(base + ext, cand)
                cands.append((name, m, cand, ext))
                stock_found += name in STOCK_VIDEO
                if len(cands) >= (5 if extra else 3):   # with the free archives: more real candidates
                    break
            log(f"  scene {i + 1}: {len(cands)} candidates ({', '.join(c[0] for c in cands) or 'none'})")
            pending[i] = cands
            out.append(None)
            continue
        media = None
        if best_first and i == 0:
            # the first second decides if people keep watching: try several sources, keep the best looking
            cands = []
            for name, step in steps:
                if "AI" in name or "3D" in name:
                    continue            # no AI calls for this contest
                m = step()
                if not m:
                    continue
                ext = ".mp4" if m["type"] == "video" else ".jpg"
                cand = f"{base}.c{len(cands)}{ext}"
                os.replace(base + ext, cand)
                cands.append((_media_score(cand, m), name, m, cand, ext))
                if len(cands) >= 3:
                    break
            if cands:
                score, name, media, cand, ext = max(cands, key=lambda c: c[0])
                os.replace(cand, base + ext)
                for c in cands:
                    if c[3] != cand and os.path.exists(c[3]):
                        os.remove(c[3])
                log(f"  scene 1: {name} (best of {len(cands)} for the opening, score {score:.2f})")
        if not media:
            for name, step in steps:
                media = step()
                if media:
                    log(f"  scene {i + 1}: {name}")
                    break
        out.append(finish(i, media, vis, base))

    if pending:
        thumbs = {i: [(c, _thumb(c[2], c[1])) for c in cands] for i, cands in pending.items()}
        thumbs = {i: [(c, t) for c, t in lst if t] for i, lst in thumbs.items()}
        options = [[(c[0], t) for c, t in thumbs.get(i, [])] for i in range(len(script["scenes"]))]
        try:
            picks = vet(script["scenes"], options)
        except Exception as exc:
            log(f"  picture check failed ({str(exc)[:100]}), keeping the first candidates")
            picks = [list(range(len(o))) for o in options]
        # second chance: where nothing fits, search again with the words the picture check suggested
        searches = dict(getattr(getattr(vet, "__self__", None), "last_searches", None) or {})
        retry = {i: q for i, q in searches.items() if i in pending and i < len(picks) and not picks[i]}
        if retry:
            extra_opts = [[] for _ in script["scenes"]]
            for i, q in sorted(retry.items()):
                base = os.path.join(run_dir, f"{prefix}{i + 1}")
                found = []
                from . import sources
                again_steps = [("Pixabay video", lambda: pixabay_video(q, base + ".mp4", used, place_words)),
                               ("Pexels video", lambda: pexels_video(q, base + ".mp4", used)),
                               ("Coverr video", lambda: sources.coverr_video(q, base + ".mp4", used))]
                if extra:
                    again_steps += [("Wikimedia clip", lambda: commons_media(q, base + ".mp4", used, video=True)),
                                    ("DVIDS video", lambda: sources.dvids(q, base + ".mp4", used, video=True))]
                again_steps += [("Pixabay photo", lambda: pixabay_photo(q, base + ".jpg", used, place_words)),
                                ("Pexels photo", lambda: pexels_photo(q, base + ".jpg", used))]
                for name, step in again_steps:
                    try:
                        m = step()
                    except Exception:
                        m = None
                    if not m:
                        continue
                    ext = ".mp4" if m["type"] == "video" else ".jpg"
                    cand = f"{base}.r{len(found)}{ext}"
                    os.replace(base + ext, cand)
                    t = _thumb(cand, m)
                    if t:
                        found.append(((name, m, cand, ext), t))
                    if len(found) >= 3:
                        break
                log(f"  scene {i + 1}: searching again for '{q}': {len(found)} new candidates")
                if found:
                    pending[i] = pending[i] + [c for c, _ in found]
                    thumbs[i] = [(c, t) for c, t in found]   # only the new ones are judged in the second check
                    extra_opts[i] = [(c[0], t) for c, t in found]
            if any(extra_opts):
                try:
                    again = vet(script["scenes"], extra_opts)
                except Exception:
                    again = [[] for _ in extra_opts]
                for i, opts in enumerate(extra_opts):
                    if opts and i < len(again):
                        picks[i] = again[i]
        map_used = [sc["visual"].get("kind") == "map" for sc in script["scenes"]]
        for i, cands in sorted(pending.items()):
            sc = script["scenes"][i]
            vis = sc["visual"]
            base = os.path.join(run_dir, f"{prefix}{i + 1}")
            ok = [thumbs[i][k][0] for k in (picks[i] if i < len(picks) else []) if k < len(thumbs[i])]
            media = None
            if ok:
                name, media, cand, ext = ok[0]
                os.replace(cand, base + ext)
                log(f"  scene {i + 1}: {name} (checked: it shows the narration)")
                if len(ok) > 1 and second:
                    name2, alt, cand2, ext2 = ok[1]
                    os.replace(cand2, base + "b" + ext2)
                    alt["src"] = f"run/{prefix}{i + 1}b{ext2}"
                    media["alt"] = alt
                    log(f"  scene {i + 1}: second shot: {name2}")
                    if len(ok) > 2:
                        name3, alt2, cand3, ext3 = ok[2]
                        os.replace(cand3, base + "c" + ext3)
                        alt2["src"] = f"run/{prefix}{i + 1}c{ext3}"
                        media["alt2"] = alt2
                        log(f"  scene {i + 1}: third shot: {name3}")
            else:
                near_map = any(map_used[j] for j in (i - 1, i + 1) if 0 <= j < len(map_used))
                if (map_fallback and i > 0 and vis.get("kind") == "media" and not near_map
                        and not any(map_used)):
                    sc["visual"] = {**vis, "kind": "map", "place": dict(map_fallback)}
                    map_used[i] = True
                    log(f"  scene {i + 1}: no picture fits, an animated map of {map_fallback.get('label')} instead")
                else:
                    prompt = vis.get("ai_prompt") or ""
                    media = ai_image(prompt, base + ".jpg", AI_STYLE_EDITORIAL) if prompt else None
                    if media:
                        log(f"  scene {i + 1}: no real picture fits, an illustration instead")
                    elif cands:
                        name, media, cand, ext = cands[0]
                        os.replace(cand, base + ext)
                        log(f"  scene {i + 1}: no picture fits, keeping {name}")
            for c in cands:
                if os.path.exists(c[2]):
                    os.remove(c[2])
            if sc["visual"].get("kind") == "map":
                out[i] = None
            else:
                out[i] = finish(i, media, vis, base, alts_done=True)
    return out
