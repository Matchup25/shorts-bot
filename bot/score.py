"""Music that follows the story (Dec 23 2026).

Before, a random piece of a random fitting track played at one level under the whole video. Now:
1. the art director (bot/drawn.py) picks the track for THIS story from the descriptions in assets/music/tracks.json;
2. arrange() finds the part of the track, and a tiny change of speed (at most 4%), that puts its beats on the scene
   changes and a rise in energy on the reveal;
3. the music supports the narrator: softer and muffled during the key question, one short breath of silence, back in on
   the beat with the answer, a little louder in the pauses, and a clean ending after the last word.
Nothing here can stop a video: assemble.build_mix() uses the old way when anything goes wrong.
"""
import re
import subprocess

import numpy as np

SR = 48000
UNDER, PAUSE = -17.0, -11.5   # music level against the narrator, in dB: while she speaks / in the pauses


def reveal(timings: list, words: list) -> tuple:
    """(start of the question, moment of the answer): the last question asked in the middle of the video, otherwise the
    scene change closest to 55% of it (then there is no question to soften)."""
    flat = [w for ws in words for w in ws]
    end = timings[-1]["end"]
    best = None
    for i, w in enumerate(flat[:-1]):
        if w["word"].rstrip("\"'”’)").endswith("?") and 0.12 * end < w["end"] < 0.82 * end:
            j = i
            while j > 0 and not re.search(r"[.!?]$", flat[j - 1]["word"]):
                j -= 1
            best = (flat[j]["start"], flat[i + 1]["start"])
    if best:
        return best
    starts = [t["start"] for t in timings[1:]] or [0.55 * end]
    r = min(starts, key=lambda s: abs(s - 0.55 * end))
    return None, r


def arrange(info: dict, length: float, cues: list, answer: float) -> tuple:
    """Best (start in the track, speed) so that beats fall on the cues and the energy rises at the answer."""
    beats = np.array(info.get("beats") or [], float)
    loud = np.array(info.get("loudness") or [], float)
    total = float(info.get("seconds") or len(loud))
    if len(beats) < 8 or total < length + 2:
        return 0.0, 1.0, 0.0
    med = float(np.median(loud))
    best = (-1e9, 0.0, 1.0)
    for speed in np.arange(0.96, 1.0401, 0.01):
        need = length * speed + 1.2
        for k, o in enumerate(beats):
            if o + need > total:
                break
            t = (beats - o) / speed          # when each beat is heard in the video
            hit = 0.0
            for c in cues:
                hit += np.exp(-(np.min(np.abs(t - c)) / 0.07) ** 2)
            da = np.abs(t - answer)
            hit += 3.0 * np.exp(-(np.min(da) / 0.05) ** 2)
            hit += 0.8 if (int(np.argmin(da)) - int(info.get("bar", 0))) % 4 == 0 else 0.0     # on the first beat of a bar
            a = int(o + answer * speed)
            before, after = loud[max(0, a - 5):a], loud[a:a + 7]
            rise = float(after.mean() - before.mean()) if len(before) and len(after) else 0.0
            first = float(loud[int(o):int(o) + 2].mean())
            body = float(loud[int(o):int(o + need)].mean())
            s = hit / (len(cues) + 3) * 2.0 + 2.2 * max(-0.3, min(0.35, rise)) + 0.8 * min(first, 0.6) + 0.8 * min(body, med)
            s += 0.25 if (k - int(info.get("bar", 0))) % 4 == 0 else 0.0
            s += 0.3 if o < 1.0 else 0.0                       # the real beginning of a piece always works
            s -= 1.5 * abs(speed - 1.0) / 0.04 * 0.12
            if s > best[0]:
                best = (s, float(o), float(speed))
    return best[1], best[2], best[0]


def _decode(path: str, start: float, seconds: float, speed: float, extra: str = "") -> np.ndarray:
    af = (f"atempo={speed:.4f}" if abs(speed - 1) > 0.002 else "anull") + (f",{extra}" if extra else "")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{seconds * speed + 0.5:.3f}", "-i", path,
                          "-af", af, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)


def _curve(points: list, n: int) -> np.ndarray:
    """Straight lines between (seconds, value) points."""
    p = sorted(points)
    return np.interp(np.arange(n) / SR, [x for x, _ in p], [y for _, y in p]).astype(np.float32)


def bed(path: str, info: dict, voice: np.ndarray, timings: list, words: list) -> tuple:
    """The music for this video, already at the right level: (stereo samples, what was done, beats in the video)."""
    n = len(voice)
    length = n / SR
    asked, answer = reveal(timings, words)
    cues = [t["start"] for t in timings[1:]]
    start, speed, _ = arrange(info, length, cues, answer)

    def fit(x):
        x = x[:n]
        return np.pad(x, ((0, n - len(x)), (0, 0))) if len(x) < n else x
    full = fit(_decode(path, start, length, speed)).copy()
    soft = fit(_decode(path, start, length, speed, "lowpass=f=650,lowpass=f=900"))

    speaking = np.abs(voice) > 0.02 * float(np.max(np.abs(voice)) or 1)
    v_rms = float(np.sqrt(np.mean(voice[speaking] ** 2))) if speaking.any() else 0.1
    m_rms = float(np.sqrt(np.mean(full ** 2))) or 0.1

    # louder in the narrator's pauses, quick but smooth
    win = int(SR * 0.16)
    talk = np.convolve(speaking.astype(np.float32), np.ones(win) / win, mode="same")
    talk = np.convolve(np.clip(talk * 1.6, 0, 1), np.ones(win) / win, mode="same")
    db = UNDER * talk + PAUSE * (1 - talk)

    last = timings[-1]["end"]
    extra = [(0.0, 3.0), (1.2, 0.0)]                         # she starts at once: the music is already there
    if asked is not None and answer - asked > 0.5:           # the question: the music holds its breath
        extra += [(max(1.3, asked - 0.2), 0.0), (max(1.5, asked + 0.35), -3.5), (answer - 0.34, -3.5)]
    extra += [(answer - 0.33, 0.0 if asked is None else -3.5), (answer, 3.5), (answer + 1.8, 0.8), (last, 0.8), (last + 0.25, 4.0)]
    db = db + _curve(extra, n)

    mask = [(0.0, 0.0), (0.12, 1.0), (max(0.2, answer - 0.32), 1.0), (max(0.25, answer - 0.24), 0.0),
            (max(0.3, answer - 0.03), 0.0), (answer, 1.0), (max(last + 0.1, length - 0.75), 1.0), (length - 0.02, 0.0)]
    gain = (10 ** (db / 20) * _curve(mask, n) * v_rms / m_rms).astype(np.float32)
    if asked is not None and answer - asked > 0.5:
        muffle = _curve([(0, 0), (max(0.1, asked - 0.1), 0), (asked + 0.4, 0.85), (answer - 0.25, 0.85), (answer - 0.01, 0), (length, 0)], n)
        full = full * (1 - muffle[:, None]) + soft * muffle[:, None]
    beats = [round((b - start) / speed, 3) for b in info.get("beats") or [] if start <= b < start + length * speed]
    off = [round(min((abs(b - c) for b in beats), default=9), 2) for c in cues + [answer]]
    note = {"from": round(start, 1), "speed": round(speed, 2), "answer": round(answer, 1), "question": asked is not None, "beat_offsets": off}
    return full * gain[:, None], note, beats


def warm_voice(x: np.ndarray, sr: int) -> np.ndarray:
    """The close, clear 'radio' sound: less rumble, a little more presence and air, steadier level."""
    res = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-af",
                          "highpass=f=80,equalizer=f=200:t=q:w=1:g=1,equalizer=f=3800:t=q:w=1.1:g=2.2,highshelf=f=7500:g=2,"
                          "acompressor=threshold=-21dB:ratio=2.4:attack=8:release=140:makeup=1.6,alimiter=limit=0.92",
                          "-f", "f32le", "-ar", str(sr), "-ac", "1", "-"], input=x.astype(np.float32).tobytes(),
                         capture_output=True, check=True).stdout
    y = np.frombuffer(res, np.float32)
    if len(y) < 0.98 * len(x):
        raise RuntimeError("voice came back too short")
    return np.pad(y, (0, max(0, len(x) - len(y))))[: len(x)].copy()
