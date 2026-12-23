"""Builds the final sound mix and the instructions (props) for the Remotion animation."""
import glob
from pathlib import Path
import json
import random
import re
import subprocess

import numpy as np
import soundfile as sf

from .util import ASSETS, log
from .voice import SR as VOICE_SR

SR = 48000
TRANSITIONS = ["zoom", "whip-left", "zoom", "whip-right", "flash"]
# documentary style (Dec 14 2026): soft dissolves and gentle zooms instead of whip pans and white flashes
TRANSITIONS_DOC = ["fade", "zoom", "fade", "fade", "zoom"]
MUSIC_UNDER_VOICE = 0.10   # music level while the narrator speaks (was 0.07)
MUSIC_IN_GAPS = 0.20       # ...and in the pauses (was 0.14)
DARK_MOODS = {"mystery", "tension", "dramatic", "epic"}


YEAR = re.compile(r"(1[0-9]|20)\d\d")
HIT_AT = 0.2    # dynamic style: seconds before the opening picture slams in (same moment in NewsShort.tsx)


def _impact(dur: float = 0.9) -> np.ndarray:
    """The opening hit (channel owner's idea, Dec 22 2026): a sharp crack on a deep boom. Loud enough to stop a
    thumb, but the loudness step keeps it inside safe levels, so it never hurts people wearing headphones."""
    n = int(SR * dur)
    t = np.linspace(0, dur, n, dtype=np.float32)
    crack = np.random.default_rng(7).normal(0, 1, n).astype(np.float32) * np.exp(-t * 55)
    freq = 120 * np.exp(-t * 9) + 45
    low = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t * 5)
    out = np.tanh(1.6 * low + 0.45 * crack)
    return (out / (np.max(np.abs(out)) + 1e-6)).astype(np.float32)


def _resample(x: np.ndarray, src: int, dst: int) -> np.ndarray:
    n = int(len(x) * dst / src)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def _whoosh(seed: int, dur: float = 0.5) -> np.ndarray:
    """Synthetic 'whoosh' (filtered noise sweep), no licence needed."""
    rng = np.random.default_rng(seed)
    n = int(SR * dur)
    noise = rng.normal(0, 1, n).astype(np.float32)
    out = np.zeros(n, np.float32)
    y = 0.0
    for i in range(n):
        p = i / n
        cutoff = 7000 * (1 - p) ** 2 + 500
        a = min(1.0, 2 * np.pi * cutoff / SR)
        y += a * (noise[i] - y)
        out[i] = y
    env = np.minimum(np.linspace(0, 1, n) / 0.35, 1) * np.exp(-np.linspace(0, 4.5, n))
    out = out * env
    return out / (np.max(np.abs(out)) + 1e-6)


def _boom(dur: float = 1.2) -> np.ndarray:
    t = np.linspace(0, dur, int(SR * dur), dtype=np.float32)
    freq = 70 * np.exp(-t * 1.5) + 38
    wave = np.sin(2 * np.pi * np.cumsum(freq) / SR)
    return (wave * np.exp(-t * 3.2)).astype(np.float32)


WHOOSH_LEVEL = 0.0   # transition sound between pictures: off (it sounded like paper being torn); was 0.16
LAST_MUSIC: dict = {}   # track used in the last mix, for the credit line in the description


LAST_BEATS: list = []    # beats of the music in the last mix (seconds from the start of the video)


def _catalog() -> dict:
    """assets/music/tracks.json: moods, beats and loudness of every track."""
    try:
        return json.loads((ASSETS / "music" / "tracks.json").read_text()).get("tracks", {})
    except Exception:
        return {}


def _music(length: int, mood: str = "") -> np.ndarray | None:
    """Background music from assets/music/ (licence and credits: assets/music/CREDITS.md).
    A track whose mood fits the story (assets/music/tracks.json), started on a beat at a point where the music is
    lively for the whole video (no quiet intro), so the same piece sounds different every time."""
    LAST_MUSIC.clear()
    LAST_BEATS.clear()
    files = sorted(glob.glob(str(ASSETS / "music" / "*.mp3")))
    if not files:
        return None
    if not mood:   # the weekly news show: only the neutral pieces it always had
        files = [f for f in files if "tanner" in f] or files
    cat = _catalog()
    moods = {Path(f).name: (cat.get(Path(f).name) or {}).get("moods") or [] for f in files}
    primary = [f for f in files if mood and moods[Path(f).name][:1] == [mood]]
    fitting = [f for f in files if mood and mood in moods[Path(f).name]]
    path = random.choice(primary or fitting or files)
    info = cat.get(Path(path).name) or {}
    try:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                             capture_output=True, check=True).stdout
        m = np.frombuffer(raw, np.float32)
        if len(m) < SR * 5:
            return None
        secs, total = length / SR, len(m) / SR
        beats = [float(b) for b in info.get("beats") or []]
        loud = info.get("loudness") or []
        start_s = None
        cands = [b for b in beats if 5 <= b <= total - secs - 2]
        if cands and loud:
            level = float(np.median(loud))
            lively = [b for b in cands if np.mean(loud[int(b):int(b + secs) + 1] or [0]) >= level]
            start_s = random.choice(lively or cands)
        if start_s is not None:
            start = int(start_s * SR)
            LAST_BEATS.extend(round(b - start_s, 3) for b in beats if start_s <= b < start_s + secs)
        else:
            latest = max(0, len(m) - length - SR * 5)   # leave room so a short video does not hit the track's end
            start = random.randint(int(SR * 5), latest) if latest > SR * 5 else 0
        m = np.concatenate([m[start:], m[:start]])
        reps = int(np.ceil(length / len(m)))
        m = np.tile(m, reps)[:length].copy()
        fade_in, fade_out = int(SR * 0.35), int(SR * 1.5)
        m[:fade_in] *= np.linspace(0, 1, fade_in)
        m[-fade_out:] *= np.linspace(1, 0, fade_out)
        name = info.get("title") or Path(path).stem.split("__")[-1].replace("-", " ").title()
        LAST_MUSIC.update({"title": name, "artist": info.get("artist", "Tanner Helland"),
                           "link": info.get("link", "github.com/tannerhelland/free-music")})
        log(f"  music: {name} (mood {mood or 'any'}, from {start / SR:.0f}s, {len(LAST_BEATS)} beats)")
        return m / (np.max(np.abs(m)) + 1e-6)
    except Exception as exc:
        log(f"  music skipped: {exc}")
        return None


def track_list() -> str:
    """The tracks an art director can choose from, one per line."""
    return "\n".join(f"- {name}: {i['about']} ({i['bpm']:.0f} bpm)" for name, i in sorted(_catalog().items()) if i.get("about") and i.get("seconds"))


def music_credit(short: bool = False) -> str:
    """Credit line required by the music licence (CC BY 4.0); empty when the last video had no music."""
    if not LAST_MUSIC:
        return ""
    if short:
        return f"🎵 \"{LAST_MUSIC['title']}\" by {LAST_MUSIC['artist']} (CC BY 4.0)"
    return (f"Music: \"{LAST_MUSIC['title']}\" by {LAST_MUSIC['artist']}, CC BY 4.0 "
            f"(creativecommons.org/licenses/by/4.0), excerpt, tempo adjusted. {LAST_MUSIC.get('link', 'github.com/tannerhelland/free-music')}")


def choose_track(mood: str = "", wanted: str = "", avoid: tuple = ()) -> str | None:
    """The track the art director asked for, or one that fits the mood and was not used in the last videos."""
    files = {Path(f).name: f for f in sorted(glob.glob(str(ASSETS / "music" / "*.mp3")))}
    cat = _catalog()
    if wanted in files and (cat.get(wanted) or {}).get("seconds"):
        return files[wanted]
    ready = [n for n in files if (cat.get(n) or {}).get("seconds")]
    fresh = [n for n in ready if cat[n].get("title") not in avoid] or ready
    fitting = [n for n in fresh if mood in (cat[n].get("moods") or [])[:1]] or [n for n in fresh if mood in (cat[n].get("moods") or [])]
    names = fitting or fresh
    return files[random.choice(names)] if names else None


def _story_mix(voice: np.ndarray, timings: list, words: list, out_wav: str, mood: str, hit: bool, track: str, avoid: tuple) -> float:
    """Narrator plus music arranged on the story (bot/score.py), in stereo."""
    from . import score
    path = choose_track(mood, track, avoid)
    if not path:
        raise RuntimeError("no music track ready")
    info = _catalog()[Path(path).name]
    try:
        voice = score.warm_voice(voice, VOICE_SR)
    except Exception as exc:
        log(f"  voice polish skipped: {exc}")
    v = _resample(voice, VOICE_SR, SR)
    music, note, beats = score.bed(path, info, v, timings, words)
    mix = np.repeat((v * 0.95)[:, None], 2, axis=1) + music * 0.95
    if hit:
        imp, at = _impact(), int(HIT_AT * SR)
        end = min(len(mix), at + len(imp))
        mix[at:end] += (imp[: end - at] * 0.6 * float(np.max(np.abs(v))))[:, None]
    LAST_MUSIC.clear()
    LAST_MUSIC.update({"title": info["title"], "artist": info["artist"], "link": info["link"]})
    LAST_BEATS[:] = beats
    log(f"  music: {info['title']} by {info['artist']} (mood {mood or 'any'}{', chosen for the story' if Path(path).name == track else ''}): {note}")
    sf.write(out_wav, _level(mix.astype(np.float32)), SR)
    return len(mix) / SR


def _level(mix: np.ndarray, target: float = -14.0) -> np.ndarray:
    """One gain for the whole video plus a peak limiter: the breaks and rises of the music stay as arranged."""
    ch = 1 if mix.ndim == 1 else mix.shape[1]
    base = ["ffmpeg", "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(SR), "-ac", str(ch), "-i", "-"]
    try:
        text = subprocess.run(base + ["-af", "ebur128", "-f", "null", "-"], input=mix.tobytes(), capture_output=True, check=True).stderr.decode()
        now = float(re.findall(r"I:\s*(-?[\d.]+) LUFS", text)[-1])
        out = subprocess.run(base[:1] + ["-v", "error"] + base[3:] + ["-af", f"volume={target - now:.2f}dB,alimiter=limit=0.84:attack=3:release=60:level=disabled",
                                                                      "-f", "f32le", "-"], input=mix.tobytes(), capture_output=True, check=True).stdout
        res = np.frombuffer(out, np.float32).reshape(-1, ch)
        if len(res) < 0.98 * len(mix):
            raise RuntimeError("audio came back too short")
        return np.pad(res, ((0, max(0, len(mix) - len(res))), (0, 0)))[: len(mix)]
    except Exception as exc:
        log(f"  loudness step skipped: {exc}")
        return mix / (float(np.max(np.abs(mix))) or 1.0) * 0.9


def build_mix(voice: np.ndarray, timings: list, out_wav: str, whoosh_at: list | None = None, mood: str = "",
              hit: bool = False, words: list | None = None, track: str = "", avoid: tuple = ()) -> float:
    if words:   # Dec 23 2026: music arranged on the story; the old way below is only the safety net
        try:
            return _story_mix(voice, timings, words, out_wav, mood, hit, track, avoid)
        except Exception as exc:
            log(f"  story music not possible ({str(exc)[:160]}), using the simple mix")
    v = _resample(voice, VOICE_SR, SR)
    mix = v * 0.95
    sfx = np.zeros_like(mix)
    boom = _boom()
    if hit:
        imp, at = _impact(), int(HIT_AT * SR)
        end = min(len(sfx), at + len(imp))
        sfx[at:end] += imp[: end - at] * 0.85
    else:
        sfx[: len(boom)] += boom[: len(sfx)] * 0.35
    if mood in DARK_MOODS and len(timings) > 1:   # a soft low hit on the twist (start of scene 2)
        at = int(max(0.0, timings[1]["start"] - 0.05) * SR)
        end = min(len(sfx), at + len(boom))
        sfx[at:end] += boom[: end - at] * 0.22
    points = whoosh_at if whoosh_at is not None else [tm["start"] for tm in timings[1:]]
    for i, at in enumerate(points if WHOOSH_LEVEL else [], start=1):
        w = _whoosh(i)
        start = max(0, int((at - 0.28) * SR))
        end = min(len(sfx), start + len(w))
        sfx[start:end] += w[: end - start] * WHOOSH_LEVEL
    mix = mix + sfx
    music = _music(len(mix), mood)
    if music is not None:
        env = np.abs(v)
        win = int(SR * 0.3)
        env = np.convolve(env, np.ones(win) / win, mode="same")
        # stories with a mood (documentary style) get more present music; the weekly show keeps the old levels
        under, gaps = (MUSIC_UNDER_VOICE, MUSIC_IN_GAPS) if mood else (0.07, 0.14)
        duck = np.where(env > 0.02, under, gaps).astype(np.float32)
        duck = np.convolve(duck, np.ones(win) / win, mode="same")
        mix = mix + music * duck
    peak = float(np.max(np.abs(mix))) or 1.0
    mix = (mix / peak * 0.92).astype(np.float32)
    sf.write(out_wav, _loudness(mix), SR)
    return len(mix) / SR


def _loudness(mix: np.ndarray, target: float = -14.0) -> np.ndarray:
    """Same loudness for every video (they ranged from -19 to -11 LUFS; YouTube plays at about -14)."""
    try:
        raw = mix.astype(np.float32).tobytes()
        res = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                              "-af", f"loudnorm=I={target}:TP=-1.5:LRA=7", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"],
                             input=raw, capture_output=True, check=True).stdout
        out = np.frombuffer(res, np.float32)
        if len(out) < 0.98 * len(mix):
            raise RuntimeError("audio came back too short")
        return np.pad(out, (0, max(0, len(mix) - len(out))))[: len(mix)]
    except Exception as exc:
        log(f"  loudness step skipped: {exc}")
        return mix


def _norm(word: str) -> str:
    return "".join(ch for ch in word.lower() if ch.isalnum())


def _flashes(script: dict, words: list) -> list:
    """Word flashes (style of the reference reel): a scene's "punch" phrase is shown one word at a time, big, on a
    plain black or white screen while it is spoken. At most one per scene, never in the first 1.5 seconds.
    If the writer gave no usable "punch", short hard-hitting sentences (the twist, "Here's why.") are used instead."""

    def make(seq):
        start, end = seq[0]["start"] - 0.04, seq[-1]["end"] + 0.12
        if start < 1.5 or not 0.5 <= end - start <= 2.8:
            return None
        return {"start": round(start, 3), "end": round(end, 3),
                "words": [{"text": w["word"], "start": round(w["start"], 3), "end": round(w["end"], 3)} for w in seq]}

    def find(punch, scene_words):
        spoken = [_norm(w["word"]) for w in scene_words]
        n = len(punch)
        for k in range(len(spoken) - n + 1):                 # exact phrase
            if spoken[k:k + n] == punch:
                return scene_words[k:k + n]
        for k in range(len(spoken) - 1):                     # writer changed a word: anchor on the first two
            if spoken[k:k + 2] == punch[:2]:
                return scene_words[k:k + min(n, 7)]
        return None

    def short_sentences(scene_words):
        out, cur = [], []
        for w in scene_words:
            cur.append(w)
            if w["word"].rstrip('"\'”’)').endswith((".", "!", "?")):
                out.append(cur)
                cur = []
        if cur:
            out.append(cur)
        return [x for x in out if 2 <= len(x) <= 7]

    chosen = {}
    for i, (sc, scene_words) in enumerate(zip(script["scenes"], words)):
        if i == 0:
            continue
        punch = [_norm(w) for w in str(sc.get("punch") or "").split() if _norm(w)]
        if len(punch) >= 2:
            seq = find(punch, scene_words)
            flash = make(seq) if seq else None
            if flash:
                chosen[i] = flash
            else:
                log(f"  punch not used in scene {i + 1}: {sc.get('punch')!r}")
    if not chosen:  # fallback: the twist of scene 2 and one more short punchy sentence
        hot = ("yet", "but", "and", "so", "heres", "thats", "now", "still", "why")
        cands = []
        for i, scene_words in enumerate(words):
            if i == 0:
                continue
            for sent in short_sentences(scene_words):
                first = _norm(sent[0]["word"])
                score = (2 if first in hot else 0) + (1 if any(ch.isdigit() for w in sent for ch in w["word"]) else 0) \
                    + (1 if i == 1 else 0)
                flash = make(sent)
                if flash and score > 0:
                    cands.append((score, i, flash))
        for score, i, flash in sorted(cands, key=lambda c: (-c[0], c[1])):
            if i not in chosen and len(chosen) < 2:
                chosen[i] = flash
    out = [chosen[i] for i in sorted(chosen)][:4]
    for k, f in enumerate(out):
        f["bg"] = "black" if k % 2 == 0 else "white"
    return out


def build_props(script: dict, timings: list, words: list, media: list, channel: str, audio_rel: str,
                duration: float, doc: bool = False, bright: bool = False) -> dict:
    """doc=True: documentary style (Dec 14 2026): slower cuts on the music's beat, soft dissolves."""
    rnd = random.Random(script["title"])
    transitions = TRANSITIONS_DOC if doc else TRANSITIONS
    offset = rnd.randint(0, len(transitions) - 1)
    scenes = []
    for i, (sc, tm, md) in enumerate(zip(script["scenes"], timings, media)):
        vis = sc["visual"]
        if vis.get("kind") == "map" and isinstance(vis.get("place"), dict):
            # geography scene: a globe turns to the place (no picture needed)
            pl = vis["place"]
            scenes.append({
                "start": round(tm["start"], 3), "end": round(tm["end"], 3), "headline": sc["headline"],
                "kind": "map", "media": {"type": "image", "src": ""},
                "place": {"label": str(pl.get("label") or pl.get("country") or "World"),
                          "country": str(pl.get("country") or ""),
                          "lat": float(pl.get("lat") or 0), "lon": float(pl.get("lon") or 0)},
                "transition": transitions[(i + offset) % len(transitions)],
            })
            continue
        md = md or {"type": "image", "src": ""}
        scene = {
            "start": round(tm["start"], 3),
            "end": round(tm["end"], 3),
            "headline": sc["headline"],
            # a year is not a quantity: "1974" would count up to "1,974" (test video of Dec 22 2026)
            "kind": "stat" if vis.get("kind") == "stat" and vis.get("value")
                    and not YEAR.fullmatch(str(vis.get("value")).strip()) else "media",
            "media": {k: v for k, v in md.items() if k not in ("alt", "alt2")},
            "transition": transitions[(i + offset) % len(transitions)],
        }
        if md.get("alt"):
            scene["media2"] = md["alt"]
        if md.get("alt2"):
            scene["media3"] = md["alt2"]
        if scene["kind"] == "stat":
            scene["stat"] = {"value": str(vis.get("value", "")), "unit": str(vis.get("unit", ""))}
        scenes.append(scene)
    flat = [{"text": w["word"], "start": round(w["start"], 3), "end": round(w["end"], 3)}
            for scene_words in words for w in scene_words]
    props = {
        "channel": channel,
        "category": script["category"],
        "audio": audio_rel,
        "duration": round(duration, 3),
        "scenes": scenes,
        "words": flat,
    }
    if script.get("label"):   # e.g. the weekly rubric, "FOOTBALL WEEK"
        props["label"] = script["label"]
    if bright:
        props["bright"] = True
    if doc:
        props["pace"] = "doc"
        if LAST_BEATS:
            props["beats"] = [b for b in LAST_BEATS if b < duration]
    flashes = _flashes(script, words)
    if doc:
        flashes = flashes[:2]   # at most two word cards: the pictures tell the story
    if bright:   # dynamic style: one word card at most, never while viewers decide whether to swipe away
        flashes = [f for f in flashes if f["start"] >= 3.0][:1]
    if flashes:
        props["flashes"] = flashes
        log(f"  word flashes: {len(flashes)} (" + " | ".join(" ".join(w['text'] for w in f['words']) for f in flashes) + ")")
    emphasis = sorted({_norm(w) for e in script.get("emphasis", []) for w in str(e).split() if len(_norm(w)) > 2})
    if not emphasis:  # writer gave none: names in the middle of a sentence (numbers are coloured anyway)
        for sc in script["scenes"]:
            toks = sc["narration"].split()
            for prev, tok in zip(toks, toks[1:]):
                if tok[:1].isupper() and not prev.endswith((".", "!", "?")) and len(_norm(tok)) > 2:
                    emphasis.append(_norm(tok))
        emphasis = sorted(set(emphasis))[:8]
    if emphasis:
        props["emphasis"] = emphasis
    return props


def write_props(props: dict, path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(props, fh, ensure_ascii=False, indent=1)
