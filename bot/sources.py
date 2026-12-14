"""More free, lawful sources of real footage and photos (added Dec 14 2026 at the channel owner's request).

Only sources whose licence allows commercial use and edits, reached through their official API:
  NASA video        images-api.nasa.gov, public domain (no key). No endorsement implied, logos avoided.
  DVIDS             U.S. Department of Defense media, public domain unless marked otherwise ("free for commercial
                    use" says the API's terms). Needs DVIDS_API_KEY (free sign-up at dvidshub.net). Items credited
                    "Courtesy" (third-party material) are skipped.
  Coverr            free stock videos, cleared for commercial use, no attribution needed (we credit "Videos by
                    Coverr" anyway, as the free API asks). Needs COVERR_API_KEY (free). Premium and AI-generated
                    clips are skipped (watermark; AI clips could pass for real news footage).
  Internet Archive  only the Prelinger Archives and FedFlix (U.S. government films) collections, and only items
                    whose licence is public domain, CC0, CC BY or CC BY-SA (no key).
  Europeana         European museums and archives, only open licences (public domain, CC0, CC BY, CC BY-SA).
                    Needs EUROPEANA_API_KEY (free account at europeana.eu).
  Smithsonian       Open Access photos, CC0 only. Needs SMITHSONIAN_API_KEY (free key from api.data.gov).

Never used: news agencies' footage (paid), YouTube "Creative Commons" videos (YouTube's terms forbid
downloading), sites without an API (scraping is against their terms).
Like media.py: no photos or clips where a face fills the picture (a licence covers the work, not a person's
right to their own image). Every function returns None when it finds nothing or anything goes wrong.
"""
import os
import re
import subprocess
from urllib.parse import quote

from . import media as M
from .util import log

MAX_BYTES = 250 * 1024 * 1024


def _open_licence(url: str) -> str:
    """'Public domain', 'CC0', 'CC BY' or 'CC BY-SA' when the licence allows commercial use and edits, else ''."""
    u = str(url or "").lower()
    if not u or re.search(r"(-nc|-nd|/nc|/nd|noncommercial|noderiv|incopyright|/inc/|/inc-)", u):
        return ""
    if "publicdomain/zero" in u or "/cc0" in u or u.endswith("cc0"):
        return "CC0"
    if "publicdomain" in u or "rightsstatements.org/vocab/noc" in u:
        return "Public domain"
    m = re.search(r"creativecommons\.org/licenses/(by(?:-sa)?)/", u)
    return ("CC " + m.group(1).upper()) if m else ""


def _download(url: str, raw: str, timeout: int = 180) -> bool:
    """Stream a file to disk; give up above MAX_BYTES."""
    try:
        with M._get(url, timeout=timeout, stream=True) as r:
            if not r.ok:
                return False
            size = 0
            with open(raw, "wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise RuntimeError("file too big")
                    fh.write(chunk)
        return size > 50_000
    except Exception as exc:
        log(f"    download failed: {str(exc)[:80]}")
        if os.path.exists(raw):
            os.remove(raw)
        return False


def _duration(path_or_url: str) -> float:
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                              path_or_url], capture_output=True, text=True, timeout=60).stdout.strip()
        return float(out or 0)
    except Exception:
        return 0.0


def _segment(src: str, raw: str, start: float, seconds: float = 15) -> bool:
    """Cut `seconds` from `start` (src may be a file or a URL: only that part is read)."""
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, start):.1f}", "-i", src, "-t", str(seconds),
                        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", raw],
                       check=True, timeout=240)
        return os.path.exists(raw) and os.path.getsize(raw) > 50_000
    except Exception as exc:
        log(f"    could not cut the clip: {str(exc)[:80]}")
        return False


def _frame_ok(clip: str) -> bool:
    """No face filling the picture in the middle of the clip."""
    frame = clip + ".f.jpg"
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "2", "-i", clip, "-frames:v", "1", frame],
                       check=False, timeout=60)
        return not os.path.exists(frame) or M._no_close_faces(frame)
    finally:
        if os.path.exists(frame):
            os.remove(frame)


def _finish_clip(src: str, path: str, start: float) -> dict | None:
    """From a downloaded file (or URL) to the vertical 1080x1920 clip used by the animation."""
    raw = path + ".seg.mp4"
    if not _segment(src, raw, start):
        return None
    if not _frame_ok(raw):
        log("    clip skipped: a face fills the picture")
        os.remove(raw)
        return None
    return M._prepare_video(raw, path)


def _seconds(value) -> float:
    """'754.3' or '00:12:34' -> seconds (0 when unknown)."""
    try:
        parts = [float(p) for p in str(value or "0").split(":")]
        return sum(p * 60 ** i for i, p in enumerate(reversed(parts)))
    except ValueError:
        return 0.0


def _bad(text: str) -> bool:
    t = (text or "").lower()
    return any(w in t for w in M.BAD_WORDS) or "©" in t or "copyright" in t


# ------------------------------------------------------------------ NASA (videos)
def nasa_video(query: str, path: str, used: set) -> dict | None:
    if not query:
        return None
    try:
        res = M._get("https://images-api.nasa.gov/search",
                     params={"q": query, "media_type": "video", "page_size": 25}).json()
        for item in res.get("collection", {}).get("items", [])[:10]:
            meta = (item.get("data") or [{}])[0]
            nasa_id = meta.get("nasa_id")
            if not nasa_id or ("nasa", nasa_id) in used or _bad(meta.get("title", "") + " " + meta.get("description", "")[:300]):
                continue
            hrefs = [a.get("href", "") for a in M._get(f"https://images-api.nasa.gov/asset/{quote(nasa_id)}")
                     .json().get("collection", {}).get("items", [])]
            pick = next((h for k in ("~medium.mp4", "~large.mp4", "~small.mp4", "~orig.mp4")
                         for h in hrefs if h.lower().endswith(k)), None)
            if not pick:
                continue
            raw = path + ".raw.mp4"
            if not _download(pick.replace("http://", "https://"), raw):
                continue
            dur = _duration(raw)
            dims = _finish_clip(raw, path, dur * 0.25 if dur > 30 else 0)   # skip the opening title cards
            os.remove(raw)
            if not dims:
                continue
            used.add(("nasa", nasa_id))
            center = meta.get("center") or ""
            return {"type": "video", **dims, "credit": f"Video: NASA{' ' + center if center else ''} (public domain)",
                    "link": f"https://images.nasa.gov/details/{quote(nasa_id)}"}
    except Exception as exc:
        log(f"    NASA video search failed: {str(exc)[:100]}")
    return None


# ------------------------------------------------------------------ DVIDS (U.S. Department of Defense)
def dvids(query: str, path: str, used: set, video: bool = True) -> dict | None:
    key = os.environ.get("DVIDS_API_KEY", "").strip()
    if not key or not query or M.is_person(query):
        return None
    try:
        params = {"api_key": key, "q": query[:100], "type": "video" if video else "image", "max_results": 15}
        if video:
            params.update({"from_duration": 6, "to_duration": 900})
        res = M._get("https://api.dvidshub.net/search", params=params).json()
        for r in res.get("results", [])[:8]:
            rid = str(r.get("id") or "")
            if not rid or ("dvids", rid) in used or _bad(f"{r.get('title', '')} {r.get('short_description', '')}"):
                continue
            asset = (M._get("https://api.dvidshub.net/asset", params={"api_key": key, "id": rid}).json()
                     .get("results") or {})
            credit = asset.get("credit")
            if not credit or (isinstance(credit, str) and "courtesy" in credit.lower()) or \
                    _bad(str(asset.get("description", ""))[:600]):
                continue   # third-party material may be copyrighted
            names = ", ".join(c.get("name", "") for c in credit if isinstance(c, dict) and c.get("name")) \
                if isinstance(credit, list) else ""
            who = names or asset.get("unit_name") or r.get("unit_name") or "U.S. Department of Defense"
            link = asset.get("url") or r.get("url") or ""
            if video:
                files = [f for f in asset.get("files") or [] if str(f.get("src", "")).lower().split("?")[0].endswith(".mp4")]
                good = [f for f in files if int(f.get("height") or 0) >= 720] or files
                if not good:
                    continue
                best = min(good, key=lambda f: int(f.get("size") or 10**12))
                raw = path + ".raw.mp4"
                if not _download(best["src"], raw):
                    continue
                dur = float(asset.get("duration") or 0) or _duration(raw)
                dims = _finish_clip(raw, path, dur * 0.2 if dur > 25 else 0)
                os.remove(raw)
                if not dims:
                    continue
                used.add(("dvids", rid))
                return {"type": "video", **dims, "credit": f"Video: {who} / DVIDS (public domain)", "link": link}
            img = asset.get("image")
            img = img.get("url") if isinstance(img, dict) else img
            if not img:
                continue
            dims = M._keep_photo(M._get(img, timeout=90).content, path)
            if not dims:
                continue
            used.add(("dvids", rid))
            return {"type": "image", **dims, "credit": f"Photo: {who} / DVIDS (public domain)", "link": link}
    except Exception as exc:
        log(f"    DVIDS search failed: {str(exc)[:100]}")
    return None


# ------------------------------------------------------------------ Coverr (free stock videos)
def coverr_video(query: str, path: str, used: set) -> dict | None:
    key = os.environ.get("COVERR_API_KEY", "").strip()
    if not key or not query:
        return None
    try:
        hits = []
        for extra in ({"filter": "is_premium:false"}, {}):
            r = M._get("https://api.coverr.co/videos", headers={"x-api-key": key},
                       params={"query": query[:100], "page_size": 15, "urls": "true", **extra})
            if r.ok:
                hits = r.json().get("hits") or []
                break
        hits.sort(key=lambda h: not h.get("is_vertical"))   # vertical clips first
        words = {w for w in query.lower().split() if len(w) > 2}
        for hit in hits:
            vid = hit.get("id")
            if not vid or ("coverr", vid) in used or hit.get("is_premium") or hit.get("is_ai_generated"):
                continue
            tags = {str(t).lower() for t in (hit.get("tags") or [])} | set(str(hit.get("title", "")).lower().split())
            if words and not (words & tags):
                continue
            url = (hit.get("urls") or {}).get("mp4") or (hit.get("urls") or {}).get("mp4_download")
            if not url:
                continue
            raw = path + ".raw.mp4"
            if not _download(url, raw):
                continue
            dims = M._prepare_video(raw, path)
            if not dims:
                continue
            used.add(("coverr", vid))
            return {"type": "video", **dims, "credit": "Video: Coverr", "link": "https://coverr.co (Videos by Coverr)"}
    except Exception as exc:
        log(f"    Coverr search failed: {str(exc)[:100]}")
    return None


# ------------------------------------------------------------------ Internet Archive (public-domain films)
def archive_film(query: str, path: str, used: set) -> dict | None:
    if not query or M.is_person(query):
        return None
    try:
        q = f"({query}) AND mediatype:movies AND (collection:prelinger OR collection:usgovfilms)"
        res = M._get("https://archive.org/advancedsearch.php",
                     params={"q": q, "fl[]": ["identifier", "title", "licenseurl", "creator"], "rows": 12,
                             "output": "json"}).json()
        for d in (res.get("response") or {}).get("docs", [])[:6]:
            ident = d.get("identifier")
            lic_url = d.get("licenseurl")
            lic = _open_licence(lic_url[0] if isinstance(lic_url, list) else lic_url)
            if not ident or not lic or ("ia", ident) in used:
                continue
            meta = M._get(f"https://archive.org/metadata/{quote(ident)}").json()
            files = [f for f in meta.get("files", []) if str(f.get("name", "")).lower().endswith(".mp4")]
            sized = [(int(f.get("size") or 0), f) for f in files]
            sized = [x for x in sized if x[0] > 1_000_000] or sized
            if not sized:
                continue
            size, f = min(sized, key=lambda x: x[0])
            length = _seconds(f.get("length"))
            url = f"https://archive.org/download/{quote(ident)}/{quote(f['name'])}"
            dims = _finish_clip(url, path, length * 0.3 if length > 60 else 10)   # past the opening titles
            if not dims:
                continue
            used.add(("ia", ident))
            creator = d.get("creator")
            creator = creator[0] if isinstance(creator, list) else creator
            who = creator or d.get("title") or ident
            return {"type": "video", **dims, "credit": f"Film: {str(who)[:60]}, {lic}, via Internet Archive",
                    "link": f"https://archive.org/details/{ident}"}
    except Exception as exc:
        log(f"    Internet Archive search failed: {str(exc)[:100]}")
    return None


# ------------------------------------------------------------------ Europeana (European museums and archives)
def europeana(query: str, path: str, used: set, video: bool = False) -> dict | None:
    key = os.environ.get("EUROPEANA_API_KEY", "").strip()
    if not key or not query or M.is_person(query):
        return None
    try:
        res = M._get("https://api.europeana.eu/record/v2/search.json",
                     params={"wskey": key, "query": query[:100], "reusability": "open", "media": "true",
                             "qf": f"TYPE:{'VIDEO' if video else 'IMAGE'}", "rows": 15}).json()
        for it in res.get("items", [])[:8]:
            iid = it.get("id")
            lic = _open_licence((it.get("rights") or [""])[0])
            urls = it.get("edmIsShownBy") or []
            if not iid or not lic or not urls or ("eu", iid) in used:
                continue
            provider = (it.get("dataProvider") or [""])[0] or "Europeana"
            creator = (it.get("dcCreator") or [""])[0]
            who = f"{creator} / {provider}" if creator else provider
            link = it.get("guid") or f"https://www.europeana.eu/item{iid}"
            if video:
                url = urls[0]
                if not re.search(r"\.(mp4|webm|ogv|mov|m4v)(\?|$)", url.lower()):
                    continue
                raw = path + ".raw.mp4"
                if not _download(url, raw):
                    continue
                dur = _duration(raw)
                dims = _finish_clip(raw, path, dur * 0.25 if dur > 30 else 0)
                os.remove(raw)
                if not dims:
                    continue
                used.add(("eu", iid))
                return {"type": "video", **dims, "credit": f"Video: {who[:70]}, {lic}, via Europeana", "link": link}
            r = M._get(urls[0], timeout=90)
            if not r.ok or "image" not in r.headers.get("content-type", "image"):
                continue
            dims = M._keep_photo(r.content, path)
            if not dims:
                continue
            used.add(("eu", iid))
            return {"type": "image", **dims, "credit": f"Photo: {who[:70]}, {lic}, via Europeana", "link": link}
    except Exception as exc:
        log(f"    Europeana search failed: {str(exc)[:100]}")
    return None


# ------------------------------------------------------------------ Smithsonian Open Access (CC0 photos)
def smithsonian_photo(query: str, path: str, used: set) -> dict | None:
    key = os.environ.get("SMITHSONIAN_API_KEY", "").strip()
    if not key or not query or M.is_person(query):
        return None
    try:
        res = M._get("https://api.si.edu/openaccess/api/v1.0/search",
                     params={"q": f"{query[:100]} AND online_media_type:Images", "api_key": key, "rows": 15}).json()
        for row in ((res.get("response") or {}).get("rows") or [])[:8]:
            content = row.get("content") or {}
            dnr = content.get("descriptiveNonRepeating") or {}
            rid = row.get("id") or dnr.get("record_ID")
            if not rid or ("si", rid) in used or _bad(row.get("title", "")):
                continue
            for media in ((dnr.get("online_media") or {}).get("media") or [])[:3]:
                if media.get("type") != "Images" or (media.get("usage") or {}).get("access") != "CC0":
                    continue
                url = media.get("content") or ""
                if not url:
                    continue
                r = M._get(url + ("&max=2000" if "deliveryService" in url and "max=" not in url else ""), timeout=90)
                if not r.ok:
                    continue
                dims = M._keep_photo(r.content, path)
                if not dims:
                    continue
                used.add(("si", rid))
                src = dnr.get("data_source") or "Smithsonian Institution"
                return {"type": "image", **dims, "credit": f"Photo: {src[:60]}, CC0, via Smithsonian Open Access",
                        "link": dnr.get("record_link") or ""}
    except Exception as exc:
        log(f"    Smithsonian search failed: {str(exc)[:100]}")
    return None
