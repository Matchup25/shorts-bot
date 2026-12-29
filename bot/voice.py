"""Agent 5a – the narrator.

Since Dec 14 2026 the Shorts use a natural, human-sounding voice from Google Gemini (text-to-speech, free daily
allowance on the GEMINI_API_KEY the bot already has), read in a tone that fits the story ("mood": mysterious,
tense, full of wonder...). ONE request per video: the whole script is read in one go, then cut into scenes at the
pauses between paragraphs. If Gemini is not available (daily allowance used up, busy, any error, or a result that
does not look right) the free open-source Kokoro voice is used, as before, so a video is never lost.
"""
import os
import re
import subprocess
import time

import numpy as np

from .util import MODELS, log

SR = 24000
GAP = 0.1  # seconds of silence between scenes (tight, steady cadence)
TAIL = 0.35  # silence after the last sentence: short, so the Short loops straight back into the hook

# How the narrator should sound for each mood the writer picks (see brain.MOODS).
MOOD_DIRECTION = {
    "mystery": "hushed, intriguing and a little mysterious, like a documentary narrator revealing a secret",
    "tension": "tense and urgent but controlled, like the narrator of a thriller trailer",
    "dramatic": "serious and gripping, putting real weight on the key facts",
    "epic": "grand and powerful, building excitement towards the payoff",
    "wonder": "amazed and curious, full of wonder at how strange the world is",
    "uplifting": "warm, bright and genuinely positive",
    "tech": "crisp, modern and confident",
    "somber": "calm, respectful and serious",
    "playful": "light, playful and amused, with a smile in the voice",
}
DEFAULT_GEMINI_VOICES = ["Charon", "Kore", "Enceladus", "Sulafat", "Algenib", "Despina"]
# tried when the model list shows none (Dec 14 2026: the list did not show the voice models to our key)
KNOWN_TTS_MODELS = ["gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts", "gemini-2.5-flash-tts"]
LAST_VOICE: dict = {}   # what the last narrate_best() used: {"engine": "gemini"|"kokoro", "voice": ..., "model": ...}
_TTS_STATE = {"daily_out": False}


def _speech_bounds(samples: np.ndarray, threshold: float = 0.012) -> tuple:
    """Find where speech really starts and ends inside a clip."""
    env = np.abs(samples)
    win = int(SR * 0.02)
    if len(env) < win * 2:
        return 0, len(samples)
    smooth = np.convolve(env, np.ones(win) / win, mode="same")
    idx = np.where(smooth > threshold)[0]
    if not len(idx):
        return 0, len(samples)
    return max(0, idx[0] - win), min(len(samples), idx[-1] + win)


def _word_times(text: str, start: float, end: float) -> list:
    """Spread the words over the spoken time (longer words and pauses get more time)."""
    words = text.split()
    weights = []
    for w in words:
        core = re.sub(r"[^\w]", "", w)
        weight = max(len(core), 2) + 1.2
        if re.search(r"[,;:]$", w):
            weight += 2.5
        elif re.search(r"[.!?]$", w):
            weight += 4.0
        weights.append(weight)
    total = sum(weights) or 1
    out, t = [], start
    for w, weight in zip(words, weights):
        dur = (end - start) * weight / total
        out.append({"word": w, "start": t, "end": t + dur})
        t += dur
    return out


_ALIGN: dict = {}
IPA = {"iː": "IY", "i": "IY", "ɪ": "IH", "ᵻ": "IH", "eɪ": "EY", "ɛ": "EH", "e": "EH", "æ": "AE", "ɑː": "AA", "ɑ": "AA", "ɒ": "AA", "ɔː": "AO", "ɔ": "AO", "oʊ": "OW", "əʊ": "OW",
       "ʊ": "UH", "uː": "UW", "u": "UW", "ʌ": "AH", "ə": "AH", "ɐ": "AH", "ɚ": "ER", "ɜː": "ER", "ɝ": "ER", "aɪ": "AY", "aʊ": "AW", "ɔɪ": "OY", "p": "P", "b": "B", "t": "T", "d": "D",
       "k": "K", "ɡ": "G", "g": "G", "tʃ": "CH", "dʒ": "JH", "f": "F", "v": "V", "θ": "TH", "ð": "DH", "s": "S", "z": "Z", "ʃ": "SH", "ʒ": "ZH", "h": "HH", "m": "M", "n": "N", "ŋ": "NG",
       "l": "L", "ɹ": "R", "r": "R", "ɾ": "T", "j": "Y", "w": "W", "ʔ": "T", "x": "K"}


def _phones(word: str) -> str:
    """How an unusual word or a number sounds, in the symbols the aligner knows."""
    from kokoro_onnx.tokenizer import Tokenizer
    tok = _ALIGN.setdefault("tok", Tokenizer())
    ipa, out, i = re.sub(r"[ˈˌ ]", "", tok.phonemize(word, "en-us")), [], 0
    while i < len(ipa):
        for n in (2, 1):
            if ipa[i:i + n] in IPA:
                out.append(IPA[ipa[i:i + n]])
                i += n
                break
        else:
            i += 1
    return " ".join(out)


def align(clip: np.ndarray, text: str) -> list | None:
    """Where every word really is in the recording (seconds), so that captions and cuts fall on the word. None = unknown."""
    try:
        from pocketsphinx import Decoder
        dec = _ALIGN.get("dec") or _ALIGN.setdefault("dec", Decoder(samprate=16000, bestpath=False, loglevel="FATAL", beam=1e-100, wbeam=1e-80, pbeam=1e-100))
        words, spoken = text.split(), []
        for w in words:
            k = re.sub(r"[^a-z']", "", w.lower()) if not re.search(r"\d", w) else ""
            if not k or dec.lookup_word(k) is None:
                name = "x" + "".join(chr(97 + ord(c) % 26) for c in w.lower())
                if dec.lookup_word(name) is None:
                    ph = _phones(re.sub(r"[^\w%$€£.,'-]", "", w).strip(".,"))
                    if not ph:
                        return None
                    dec.add_word(name, ph, True)
                k = name
            spoken.append(k)
        n = int(len(clip) * 16000 / SR)
        pcm = np.interp(np.linspace(0, len(clip) - 1, n), np.arange(len(clip)), clip)
        pcm = (np.clip(pcm / (np.max(np.abs(pcm)) + 1e-6) * 0.9, -1, 1) * 32767).astype(np.int16).tobytes()
        dec.set_align_text(" ".join(spoken))
        dec.start_utt()
        dec.process_raw(pcm, full_utt=True)
        dec.end_utt()
        seg = [s for s in dec.seg() or [] if not s.word.startswith(("<", "[", "+"))]
        if len(seg) != len(words):
            return None
        return [{"word": w, "start": s.start_frame / 100, "end": (s.end_frame + 1) / 100} for w, s in zip(words, seg)]
    except Exception as exc:
        log(f"    word timing estimated ({str(exc)[:90]})")
        return None


def place_words(clip: np.ndarray, text: str, cursor: float) -> list:
    dur = len(clip) / SR
    real = align(clip, text)
    if real:
        return [{"word": w["word"], "start": cursor + w["start"], "end": cursor + w["end"]} for w in real]
    return _word_times(text, cursor + 0.03, cursor + dur - 0.05)


def fit_length(audio: np.ndarray, timings: list, words: list, low: float, high: float) -> tuple:
    """A slightly slower or faster reading (same pitch, at most 12%) so that the Short lasts between low and high seconds."""
    now = len(audio) / SR
    f = now / high if now > high else now / low if now < low else 1.0
    f = min(1.12, max(0.9, f))
    if abs(f - 1) < 0.005:
        return audio, timings, words
    res = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-filter:a", f"atempo={f:.4f}",
                          "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"], input=audio.astype(np.float32).tobytes(), capture_output=True, check=True)
    out = np.frombuffer(res.stdout, np.float32).copy()
    log(f"  length: {now:.1f}s -> {len(out) / SR:.1f}s")
    move = lambda d: {**d, "start": d["start"] / f, "end": d["end"] / f}
    return out, [move(t) for t in timings], [[move(w) for w in ws] for ws in words]


def narrate(scenes: list, voice: str, speed: float, gap: float = GAP, tail: float = TAIL) -> tuple:
    """Return (audio samples, scene timings, word timings)."""
    from kokoro_onnx import Kokoro
    kokoro = Kokoro(str(MODELS / "kokoro-v1.0.onnx"), str(MODELS / "voices-v1.0.bin"))
    pieces, timings, words = [np.zeros(int(SR * 0.08), dtype=np.float32)], [], []
    cursor = 0.08
    for i, scene in enumerate(scenes):
        text = scene["narration"].replace("—", ", ").replace("–", ", ")
        lang = "en-gb" if voice.startswith("b") else "en-us"   # British voices need British pronunciation
        samples, sr = kokoro.create(text, voice=voice, speed=speed, lang=lang)
        assert sr == SR
        a, b = _speech_bounds(samples)
        clip = samples[a:b].astype(np.float32)
        dur = len(clip) / SR
        timings.append({"start": cursor, "end": cursor + dur})
        words.append(place_words(clip, scene["narration"], cursor))
        pieces.append(clip)
        pause = gap if i < len(scenes) - 1 else tail
        pieces.append(np.zeros(int(SR * pause), dtype=np.float32))
        cursor += dur + pause
        log(f"  scene {i+1}: {dur:.1f}s of speech")
    audio = np.concatenate(pieces)
    peak = float(np.max(np.abs(audio))) or 1.0
    audio = (audio / peak * 0.89).astype(np.float32)
    return audio, timings, words


# ---------------------------------------------------------------------------------------------- Gemini voice
API = "https://generativelanguage.googleapis.com/v1beta"


def _api(method: str, path: str, key: str, **kw):
    """Gemini REST call. Plain HTTP on purpose: on Dec 14 2026 the google-genai SDK sent the voice settings in a
    form the API refused ('Invalid JSON payload ... voice_config'), so the voice did not depend on it."""
    import requests
    r = requests.request(method, f"{API}/{path}", headers={"x-goog-api-key": key}, timeout=kw.pop("timeout", 180), **kw)
    if not r.ok:
        raise RuntimeError(f"{r.status_code} {r.text[:600]}")
    return r.json()


def _tts_models(key: str, cfg: dict) -> list:
    """Gemini text-to-speech models: the ones in config first, then any other TTS model the key can use
    (newest flash first; pro last, as it usually has no free allowance), then known names."""
    wanted = [m for m in ((cfg.get("tts") or {}).get("gemini_models") or []) if m]
    found, listed, token = [], 0, ""
    try:
        for _ in range(10):
            data = _api("GET", "models", key, params={"pageSize": 1000, **({"pageToken": token} if token else {})},
                        timeout=30)
            for m in data.get("models", []):
                listed += 1
                name = str(m.get("name", "")).replace("models/", "")
                if "tts" in name.lower() and "generateContent" in (m.get("supportedGenerationMethods") or ["generateContent"]):
                    found.append(name)
            token = data.get("nextPageToken") or ""
            if not token:
                break
    except Exception as exc:
        log(f"    could not list the Gemini voice models: {str(exc)[:160]}")

    def rank(name):
        nums = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)", name)[:1]] or [0.0]
        return ("pro" in name, -nums[0], "preview" in name)
    models = list(dict.fromkeys(wanted + sorted(found, key=rank) + KNOWN_TTS_MODELS))[:6]
    log(f"    Gemini voice models: {len(found)} found among {listed} listed; trying {models}")
    return models


def _scene_weights(text: str) -> float:
    """Rough speaking time of a text (same weights as _word_times)."""
    total = 0.0
    for w in text.split():
        core = re.sub(r"[^\w]", "", w)
        total += max(len(core), 2) + 1.2 + (2.5 if re.search(r"[,;:]$", w) else 4.0 if re.search(r"[.!?]$", w) else 0)
    return total


def _silences(samples: np.ndarray, min_len: float = 0.12) -> tuple:
    """Pauses inside the speech: list of (start, end) in seconds, plus where speech starts and ends."""
    env = np.abs(samples)
    win = int(SR * 0.02)
    smooth = np.convolve(env, np.ones(win) / win, mode="same")
    loud = smooth > max(0.012, 0.03 * float(np.max(smooth) or 1.0))
    idx = np.where(loud)[0]
    if not len(idx):
        return [], 0.0, len(samples) / SR
    first, last = idx[0], idx[-1]
    out, run = [], None
    for i in range(first, last):
        if not loud[i]:
            run = i if run is None else run
        elif run is not None:
            if (i - run) / SR >= min_len:
                out.append((run / SR, i / SR))
            run = None
    return out, first / SR, last / SR


def _split_points(samples: np.ndarray, scenes: list) -> list | None:
    """Where one scene ends and the next begins: the longest pause near where each boundary is expected."""
    pauses, s0, s1 = _silences(samples)
    weights = [_scene_weights(sc["narration"]) for sc in scenes]
    total = sum(weights) or 1.0
    mean_len = (s1 - s0) / len(scenes)
    cuts, done, prev = [], 0.0, s0
    for w in weights[:-1]:
        done += w
        expected = s0 + (s1 - s0) * done / total
        window = [p for p in pauses if p[0] > prev + 0.3 and abs((p[0] + p[1]) / 2 - expected) < 0.45 * mean_len]
        if not window:
            return None
        best = max(window, key=lambda p: (p[1] - p[0]) - 0.15 * abs((p[0] + p[1]) / 2 - expected))
        cut = (best[0] + best[1]) / 2
        cuts.append(cut)
        prev = cut
    return cuts


def _speed_up(samples: np.ndarray, factor: float) -> np.ndarray:
    """Faster speech with the same pitch (ffmpeg atempo)."""
    if factor <= 1.01:
        return samples
    res = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                          "-filter:a", f"atempo={factor:.3f}", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"],
                         input=samples.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(res.stdout, np.float32).copy()


def _gemini_audio(key: str, model: str, voice: str, prompt: str) -> np.ndarray:
    import base64
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    data = _api("POST", f"models/{model}:generateContent", key, json=body)
    parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
    inline = next((p.get("inlineData") or p.get("inline_data") for p in parts
                   if p.get("inlineData") or p.get("inline_data")), None)
    if not inline:
        raise RuntimeError(f"no audio in the answer: {str(data)[:200]}")
    raw = base64.b64decode(inline.get("data", ""))
    mime = inline.get("mimeType") or inline.get("mime_type") or ""
    rate = int((re.search(r"rate=(\d+)", mime) or [None, SR])[1])
    pcm = np.frombuffer(raw[: len(raw) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
    if rate != SR:
        n = int(len(pcm) * SR / rate)
        pcm = np.interp(np.linspace(0, len(pcm) - 1, n), np.arange(len(pcm)), pcm).astype(np.float32)
    return pcm


def narrate_gemini(scenes: list, voice: str, mood: str, cfg: dict, gap: float = GAP, tail: float = TAIL):
    """The Gemini voice, or None when it cannot be used right now (the caller then uses Kokoro)."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    tcfg = cfg.get("tts") or {}
    if not key or tcfg.get("engine", "gemini") != "gemini" or _TTS_STATE["daily_out"]:
        return None
    direction = MOOD_DIRECTION.get(mood) or MOOD_DIRECTION["mystery"]
    script = "\n\n".join(sc["narration"].replace("—", ", ").replace("–", ", ") for sc in scenes)
    persona = str(tcfg.get("persona") or "You are a captivating storyteller narrating a short documentary video.").strip()
    prompt = (f"Read the following script aloud. {persona} For this story sound {direction}. Completely natural and "
              "human, never like someone reading a text: vary your pitch and pace, keep an engaging, steady pace. Pause "
              "for a full second between paragraphs (only there). Say exactly these words and nothing else:\n\n" + script)
    n_words = sum(len(sc["narration"].split()) for sc in scenes)
    for model in _tts_models(key, cfg):
        for attempt in range(2):
            try:
                pcm = _gemini_audio(key, model, voice, prompt)
            except Exception as exc:
                msg = str(exc)
                if "PerDay" in msg or "per day" in msg.lower() or "limit: 0" in msg:
                    log(f"    {model}: daily allowance used up")
                    break
                if "404" in msg or "NOT_FOUND" in msg or "not supported" in msg.lower():
                    log(f"    {model}: not available to our key")
                    break
                log(f"    {model} not available ({msg[:200]})")
                if attempt == 0 and ("429" in msg or "503" in msg or "UNAVAILABLE" in msg):
                    time.sleep(25)
                    continue
                break
            peak = float(np.max(np.abs(pcm))) if len(pcm) else 0.0
            if peak < 0.01:
                log(f"    {model}: empty audio")
                break
            pcm = pcm / peak * 0.9
            _, s0, s1 = _silences(pcm)
            speech = s1 - s0
            rate = n_words / max(speech, 0.1)
            if not 1.6 <= rate <= 4.2:   # far too long or too short: not the script as written
                log(f"    {model}: the reading does not match the script ({rate:.1f} words/s), not used")
                break
            target = float(tcfg.get("words_per_second", 2.75))
            factor = min(float(tcfg.get("max_speedup", 1.15)), target / rate)
            try:
                pcm = _speed_up(pcm, factor)
            except Exception as exc:
                log(f"    speed-up skipped: {exc}")
            cuts = _split_points(pcm, scenes)
            if cuts is None:
                log(f"    {model}: could not find the pauses between scenes{', reading it again' if attempt == 0 else ', not used'}")
                continue
            bounds = [0.0] + cuts + [len(pcm) / SR]
            # every scene must take about as long as its words need: otherwise a cut is in the wrong place
            per = [(bounds[k + 1] - bounds[k]) / max(_scene_weights(sc["narration"]), 1.0) for k, sc in enumerate(scenes)]
            mid = sorted(per)[len(per) // 2]
            if any(not 0.55 * mid <= x <= 1.8 * mid for x in per):
                log(f"    {model}: the scenes do not line up with the pauses{', reading it again' if attempt == 0 else ', not used'}")
                continue
            pieces, timings, words = [np.zeros(int(SR * 0.08), dtype=np.float32)], [], []
            cursor = 0.08
            for i, scene in enumerate(scenes):
                seg = pcm[int(bounds[i] * SR):int(bounds[i + 1] * SR)]
                a, b = _speech_bounds(seg)
                clip = seg[a:b].astype(np.float32)
                dur = len(clip) / SR
                if dur < 0.4:
                    log(f"    {model}: scene {i + 1} came out empty, not used")
                    return None
                timings.append({"start": cursor, "end": cursor + dur})
                words.append(place_words(clip, scene["narration"], cursor))
                pieces.append(clip)
                pause = gap if i < len(scenes) - 1 else tail
                pieces.append(np.zeros(int(SR * pause), dtype=np.float32))
                cursor += dur + pause
                log(f"  scene {i + 1}: {dur:.1f}s of speech")
            audio = np.concatenate(pieces)
            audio = (audio / (float(np.max(np.abs(audio))) or 1.0) * 0.89).astype(np.float32)
            LAST_VOICE.clear()
            LAST_VOICE.update({"engine": "gemini", "voice": voice, "model": model, "mood": mood,
                               "speedup": round(max(1.0, factor), 2)})
            log(f"  Gemini voice {voice} ({model}, {mood}, speed x{max(1.0, factor):.2f})")
            return audio, timings, words
    log("    no Gemini voice model worked this time")
    _TTS_STATE["daily_out"] = True   # don't spend more time on it in this run
    return None


def pick_gemini_voice(cfg: dict, n: int) -> str:
    voices = (cfg.get("tts") or {}).get("gemini_voices") or DEFAULT_GEMINI_VOICES
    forced = os.environ.get("GEMINI_VOICE_OVERRIDE", "").strip()
    return forced or voices[n % len(voices)]


def narrate_best(scenes: list, kokoro_voice: str, speed: float, cfg: dict, mood: str = "", n: int = 0) -> tuple:
    """Gemini's human-sounding voice when available, otherwise Kokoro (never fails because of Gemini)."""
    test = bool((cfg.get("tts") or {}).get("ab_test")) and n % 2 == 1   # voice test: every other video
    tcfg = cfg.get("tts") or {}
    gap, tail = float(tcfg.get("gap", GAP)), float(tcfg.get("tail", TAIL))
    kokoro_voice = os.environ.get("VOICE_OVERRIDE", "").strip() or tcfg.get("kokoro_voice") or kokoro_voice
    try:
        res = None if test else narrate_gemini(scenes, pick_gemini_voice(cfg, n), mood or "mystery", cfg, gap, tail)
        if res:
            return res
    except Exception as exc:
        log(f"  Gemini voice not used ({str(exc)[:120]})")
    log(f"  voice: Kokoro {kokoro_voice} ({'voice test' if test else 'fallback'})")
    res = narrate(scenes, kokoro_voice, speed, gap, tail)
    LAST_VOICE.clear()
    LAST_VOICE.update({"engine": "kokoro", "voice": kokoro_voice})
    return res


def voice_label() -> str:
    """For data/history.json: 'gemini:Charon' or the Kokoro voice name."""
    if LAST_VOICE.get("engine") == "gemini":
        return f"gemini:{LAST_VOICE['voice']}"
    return LAST_VOICE.get("voice", "")
