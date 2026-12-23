"""One-off lab: samples of the Gemini voices and the Kevin MacLeod catalogue (CC BY 4.0)."""
import json, os, pathlib, sys
sys.path.insert(0, ".")
import requests, soundfile as sf
from bot import voice
out = pathlib.Path("lab"); out.mkdir(exist_ok=True)
T = ["Iceland's babies nap outside in the freezing cold.", "And their parents do it on purpose. Why?",
     "Fresh air, better sleep, and one very old habit.", "Would you try it? Probably not."]
D = ("Read the following script aloud. You are a woman of about thirty, a journalist who tells one surprising story a day to a friend. "
     "Bright, clear, smooth voice, very close to the microphone, medium-high pitch, relaxed and lively, never announcing or selling. "
     "Steady pace, short pauses. Lift your pitch and stretch the vowel a little on names, numbers and the key word of each sentence. "
     "Ask questions as if you really wanted to know. Say the last sentence dry, with a small ironic smile. "
     "Say exactly these words and nothing else:\n\n") + "\n\n".join(T)
key = os.environ["GEMINI_API_KEY"]
for v in os.environ.get("VOICES", "").split():
    try:
        x = voice._gemini_audio(key, "gemini-2.5-flash-preview-tts", v, D)
        sf.write(out / f"{v}.wav", x, voice.SR); print("voice", v, len(x) / voice.SR)
    except Exception as e:
        print("voice", v, "failed:", str(e)[:300])
H = {"User-Agent": "Mozilla/5.0 (shorts-bot; background music under CC BY 4.0)"}
if os.environ.get("CATALOG"):
    for u in ("https://incompetech.com/music/royalty-free/pieces.json",):
        r = requests.get(u, headers=H, timeout=60); print(u, r.status_code, len(r.content), r.headers.get("content-type"))
        if r.ok: (out / "pieces.json").write_bytes(r.content)
for name in [x for x in os.environ.get("TRACKS", "").split("|") if x]:
    r = requests.get("https://incompetech.com/music/royalty-free/mp3-royaltyfree/" + requests.utils.quote(name), headers=H, timeout=120)
    print(name, r.status_code, len(r.content))
    if r.ok and len(r.content) > 200000: (out / name.replace(" ", "_")).write_bytes(r.content)
