"""
Tamil Text-to-Speech website (free, open-source stack).

Engine : edge-tts (open-source Python library, uses the free Microsoft Edge
         "Read Aloud" neural voices - no API key, no payment).
Server : Flask.

Unlimited text: long text is split into sentence-based chunks, each chunk is
synthesised (several in parallel), then the MP3 pieces are joined into one
file. Sentence timings are kept so the page can highlight the text while the
audio plays.
"""

import asyncio
import os
import re
import threading
import time
import uuid

import edge_tts
from flask import Flask, abort, jsonify, render_template, request, send_file

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(OUT_DIR, exist_ok=True)

# edge-tts output format: audio-24khz-48kbitrate-mono-mp3 (constant bitrate)
BYTES_PER_SECOND = 48000 / 8
CHUNK_CHARS = 1500          # characters per request (safe size)
PARALLEL = 4                # chunks synthesised at the same time
MAX_RETRIES = 3
KEEP_FILES_HOURS = 24

VOICES = [
    {"id": "ta-IN-PallaviNeural", "name": "பல்லவி (Pallavi)", "gender": "பெண்", "region": "இந்தியா", "name_en": "Pallavi", "gender_en": "Female", "region_en": "India"},
    {"id": "ta-IN-ValluvarNeural", "name": "வள்ளுவர் (Valluvar)", "gender": "ஆண்", "region": "இந்தியா", "name_en": "Valluvar", "gender_en": "Male", "region_en": "India"},
    {"id": "ta-LK-SaranyaNeural", "name": "சரண்யா (Saranya)", "gender": "பெண்", "region": "இலங்கை", "name_en": "Saranya", "gender_en": "Female", "region_en": "Sri Lanka"},
    {"id": "ta-LK-KumarNeural", "name": "குமார் (Kumar)", "gender": "ஆண்", "region": "இலங்கை", "name_en": "Kumar", "gender_en": "Male", "region_en": "Sri Lanka"},
    {"id": "ta-MY-KaniNeural", "name": "கனி (Kani)", "gender": "பெண்", "region": "மலேசியா", "name_en": "Kani", "gender_en": "Female", "region_en": "Malaysia"},
    {"id": "ta-MY-SuryaNeural", "name": "சூர்யா (Surya)", "gender": "ஆண்", "region": "மலேசியா", "name_en": "Surya", "gender_en": "Male", "region_en": "Malaysia"},
    {"id": "ta-SG-VenbaNeural", "name": "வெண்பா (Venba)", "gender": "பெண்", "region": "சிங்கப்பூர்", "name_en": "Venba", "gender_en": "Female", "region_en": "Singapore"},
    {"id": "ta-SG-AnbuNeural", "name": "அன்பு (Anbu)", "gender": "ஆண்", "region": "சிங்கப்பூர்", "name_en": "Anbu", "gender_en": "Male", "region_en": "Singapore"},
]
VOICE_IDS = {v["id"] for v in VOICES}

# Moods: the free Edge voices have no emotion styles for Tamil, so each mood
# is a tuned mix of speed (rate %), pitch (Hz) and loudness (volume %),
# added on top of the user's own slider values.
MOODS = [
    {"id": "normal", "en": "Normal",  "ta": "இயல்பு",     "emoji": "🙂", "rate": 0,   "pitch": 0,   "volume": 0},
    {"id": "happy", "en": "Happy",   "ta": "மகிழ்ச்சி",  "emoji": "😊", "rate": 10,  "pitch": 14,  "volume": 5},
    {"id": "excited", "en": "Excited", "ta": "உற்சாகம்",   "emoji": "🤩", "rate": 22,  "pitch": 24,  "volume": 15},
    {"id": "sad", "en": "Sad",     "ta": "சோகம்",      "emoji": "😢", "rate": -22, "pitch": -14, "volume": -15},
    {"id": "angry", "en": "Angry",   "ta": "கோபம்",      "emoji": "😠", "rate": 14,  "pitch": 4,   "volume": 30},
    {"id": "fear", "en": "Fear",    "ta": "பயம்",       "emoji": "😨", "rate": 16,  "pitch": 20,  "volume": -12},
    {"id": "calm", "en": "Calm",    "ta": "அமைதி",      "emoji": "😌", "rate": -14, "pitch": -6,  "volume": -10},
    {"id": "soft", "en": "Soft",    "ta": "மென்மை",     "emoji": "🤫", "rate": -12, "pitch": 4,   "volume": -35},
    {"id": "story", "en": "Story",   "ta": "கதை",        "emoji": "📖", "rate": -8,  "pitch": 4,   "volume": 0},
    {"id": "news", "en": "News",    "ta": "செய்தி",      "emoji": "📰", "rate": 4,   "pitch": -4,  "volume": 8},
]
MOOD_BY_ID = {m["id"]: m for m in MOODS}
# tag lookup: [happy] or [மகிழ்ச்சி] both work
MOOD_TAGS = {}
for _m in MOODS:
    MOOD_TAGS[_m["id"]] = _m["id"]
    MOOD_TAGS[_m["ta"]] = _m["id"]
TAG_RE = re.compile(r"\[\s*([^\[\]\n]{1,80}?)\s*\]")

# ------------------------------------------------ typed (free-text) moods
# The user can type how the voice should sound, in Tamil, Tanglish or
# English ("ரொம்ப கோபமா வேகமா பேசு", "soft romantic", "thatha maadhiri").
# Each keyword group adds (rate %, pitch Hz, volume %). Tamil words are
# matched by stem, so கோபம் / கோபமா / கோபத்துடன் all match "கோப".
MOOD_WORDS = [
    # label,             emoji, (rate, pitch, vol), stems
    ("கோபம்",            "😠", (14, 4, 30),   ["கோப", "ஆத்திர", "ஆவேச", "கடுப்", "angry", "anger", "furious", "rage", "kobam", "kopam", "kovam", "kobama", "aathira", "kaduppu"]),
    ("மகிழ்ச்சி",        "😊", (10, 14, 5),   ["மகிழ", "சந்தோஷ", "சந்தோச", "ஜாலி", "happy", "joy", "cheer", "jolly", "santhosh", "sandhosh", "magizh", "jaali", "jolly"]),
    ("உற்சாகம்",         "🤩", (22, 24, 15),  ["உற்சாக", "ஆர்வ", "excit", "energ", "thrill", "hype", "utsaa", "urchaa", "aarva"]),
    ("சோகம்",            "😢", (-22, -14, -15), ["சோக", "வருத்த", "அழு", "கண்ணீர", "துக்க", "துயர", "sad", "cry", "crying", "depress", "sogam", "sokam", "varutha", "azhu", "kanneer", "dhukka"]),
    ("பயம்",             "😨", (16, 20, -12), ["பய", "நடுங்", "பீதி", "fear", "scare", "afraid", "horror", "terrif", "bayam", "payam", "nadung"]),
    ("அமைதி",            "😌", (-14, -6, -10), ["அமைதி", "நிதான", "calm", "relax", "peace", "chill", "amaithi", "amaidhi", "nidhana"]),
    ("மெதுவாக",          "🐢", (-20, 0, 0),   ["மெதுவ", "மெல்ல", "slow", "methuva", "medhuva", "mella"]),
    ("வேகமாக",           "⚡", (22, 0, 0),    ["வேக", "சீக்கிர", "விரைவ", "fast", "quick", "speed", "rapid", "vegama", "vega", "seekiram", "sikkiram"]),
    ("மென்மை",           "🤫", (-6, 2, -30),  ["மென்மை", "ரகசிய", "கிசுகிசு", "soft", "whisper", "gentle", "menmai", "ragasiya", "rahasiya", "kisukisu"]),
    ("சத்தமாக",          "📢", (4, 6, 30),    ["சத்த", "உரக்க", "கத்த", "loud", "shout", "yell", "scream", "satham", "sathama", "urakka", "kathu", "kathi"]),
    ("குழந்தை குரல்",     "🧒", (6, 25, 0),    ["குழந்தை", "குட்டி", "சின்ன பைய", "child", "kid", "baby", "kuzhandha", "kozhandha", "kutti", "chinna paiya"]),
    ("கனமான குரல்",       "🎙️", (-8, -20, 10), ["கனமா", "ஆழ்ந்த", "கம்பீர", "வில்லன", "deep", "heavy", "bass", "villain", "majestic", "kanama", "gambeera", "kambeera", "villan"]),
    ("வயதானவர்",          "👴", (-20, -8, -5), ["வயதான", "தாத்தா", "பாட்டி", "முதிய", "old", "grandpa", "grandma", "elder", "thatha", "paati", "paatti", "vayasa"]),
    ("காதல்",            "💖", (-12, 4, -15), ["காதல", "அன்பா", "அன்புட", "ரொமான்", "love", "romantic", "romance", "kaadhal", "kadhal", "anba", "anbaa"]),
    ("தீவிரம் / செய்தி",  "📰", (4, -6, 8),    ["செய்தி", "தீவிர", "அதிகார", "serious", "news", "formal", "official", "seithi", "seidhi", "theevira"]),
    ("கதை சொல்லல்",       "📖", (-8, 4, 0),    ["கதை", "story", "narrat", "kadhai", "kathai"]),
    ("ஆச்சரியம்",         "😲", (10, 28, 12),  ["ஆச்சர்ய", "ஆச்சரிய", "வியப்ப", "அதிர்ச்சி", "surprise", "shock", "wow", "amaz", "aacharya", "achariya", "adhirchi"]),
    ("சோர்வு",           "😴", (-26, -10, -20), ["சோர்வ", "தூக்க", "களைப்ப", "tired", "sleepy", "lazy", "sorva", "thookam", "thooka", "kalaippa"]),
    ("தன்னம்பிக்கை",      "💪", (8, -2, 22),   ["தன்னம்பிக்கை", "உத்வேக", "வீர", "motivat", "confiden", "inspir", "powerful", "mass", "veera", "thannambikkai"]),
    ("நகைச்சுவை",         "😂", (12, 16, 5),   ["காமெடி", "நகைச்சுவ", "சிரிப்ப", "comedy", "funny", "joke", "comedy", "sirippa"]),
]
LABEL_EN = {
    "கோபம்": "Angry", "மகிழ்ச்சி": "Happy", "உற்சாகம்": "Excited", "சோகம்": "Sad",
    "பயம்": "Fear", "அமைதி": "Calm", "மெதுவாக": "Slow", "வேகமாக": "Fast",
    "மென்மை": "Soft", "சத்தமாக": "Loud", "குழந்தை குரல்": "Child voice",
    "கனமான குரல்": "Deep voice", "வயதானவர்": "Old person", "காதல்": "Romantic",
    "தீவிரம் / செய்தி": "Serious / news", "கதை சொல்லல்": "Storytelling",
    "ஆச்சரியம்": "Surprised", "சோர்வு": "Tired", "தன்னம்பிக்கை": "Confident",
    "நகைச்சுவை": "Funny", "அதிகமாக": "Strong", "கொஞ்சமாக": "Mild",
}
MSG = {
    "not_understood": {
        "ta": "இந்த மனநிலை புரியவில்லை. உதாரணம்: \"ரொம்ப கோபமா\", \"மெதுவா சோகமா\", "
              "\"thatha maadhiri\", \"soft romantic\".",
        "en": "Couldn't understand this mood. Try e.g. \"very angry\", \"slow and sad\", "
              "\"like an old man\", \"soft romantic\".",
    },
    "empty": {"ta": "உரை (text) காலியாக உள்ளது.", "en": "The text is empty."},
    "only_tags": {"ta": "படிக்க உரை இல்லை (tags மட்டும் உள்ளது).",
                  "en": "There is nothing to read (only tags)."},
    "tts_failed": {"ta": "குரல் உருவாக்க முடியவில்லை. இணைய இணைப்பைச் சரிபார்க்கவும்.",
                   "en": "Could not create the voice. Please check the internet connection."},
}


def msg(key, lang):
    return MSG[key].get(lang if lang in ("ta", "en") else "ta")


def _label(emoji, ta):
    return {"emoji": emoji, "ta": ta, "en": LABEL_EN.get(ta, ta)}


STRONG_WORDS = ["ரொம்ப", "மிக", "அதிக", "செம்ம", "very", "too", "extremely", "super", "romba", "rombo", "semma", "migavum", "athiga"]
MILD_WORDS = ["கொஞ்ச", "சற்று", "லேசா", "slightly", "little", "bit", "konjam", "lesa", "satru"]


def _has(desc, stems):
    for s in stems:
        if s.isascii():
            if re.search(r"(?<![a-z])" + re.escape(s), desc):
                return True
        elif s in desc:
            return True
    return False


def interpret_mood(desc: str):
    """Free-text mood -> {'rate','pitch','volume','matched':[...]} or None."""
    d = desc.lower().strip()
    if not d:
        return None
    rate = pitch = vol = 0.0
    matched = []
    for label, emoji, (r, p, v), stems in MOOD_WORDS:
        if _has(d, stems):
            rate, pitch, vol = rate + r, pitch + p, vol + v
            matched.append(_label(emoji, label))
    if not matched:
        return None
    factor = 1.0
    if _has(d, STRONG_WORDS):
        factor, matched = 1.6, matched + [_label("🔥", "அதிகமாக")]
    elif _has(d, MILD_WORDS):
        factor, matched = 0.5, matched + [_label("🌱", "கொஞ்சமாக")]
    return {"rate": num(rate * factor, -50, 100),
            "pitch": num(pitch * factor, -50, 50),
            "volume": num(vol * factor, -50, 50),
            "matched": matched}


def resolve_mood(key: str, custom: dict):
    """Built-in mood, user-saved custom mood, or typed description.
    Returns {'key','label','rate','pitch','volume'} or None."""
    key = (key or "").strip()
    mood_id = MOOD_TAGS.get(key) or MOOD_TAGS.get(key.lower())
    if mood_id:
        m = MOOD_BY_ID[mood_id]
        return {"key": mood_id, "label": f"{m['emoji']} {m['ta']}",
                "rate": m["rate"], "pitch": m["pitch"], "volume": m["volume"]}
    if key in custom:
        c = custom[key]
        return {"key": key, "label": f"✨ {key}", "rate": num(c.get("rate"), -50, 100),
                "pitch": num(c.get("pitch"), -50, 50), "volume": num(c.get("volume"), -50, 50)}
    it = interpret_mood(key)
    if it:
        return {"key": key, "label": f"✨ {key}", **{k: it[k] for k in ("rate", "pitch", "volume")}}
    return None


def split_by_mood(text: str, default: dict, custom: dict):
    """'[சோகம்] text [ரொம்ப கோபமா] text' -> [(mood, 'text'), (mood, 'text')].
    Tags that match no mood are left as normal text."""
    parts, mood, pos, buf = [], default, 0, ""
    for m in TAG_RE.finditer(text):
        found = resolve_mood(m.group(1), custom)
        if not found:
            continue
        buf += text[pos:m.start()]
        if buf.strip():
            parts.append((mood, buf.strip()))
        buf, mood, pos = "", found, m.end()
    buf += text[pos:]
    if buf.strip():
        parts.append((mood, buf.strip()))
    return parts

app = Flask(__name__)
JOBS = {}
JOBS_LOCK = threading.Lock()


# ---------------------------------------------------------------- text utils
def clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_sentences(text: str):
    """Split on Tamil/English sentence enders and line breaks."""
    parts = re.split(r"(?<=[.!?।॥])\s+|\n+", text)
    return [p.strip() for p in parts if p and p.strip()]


def make_chunks(text: str, limit: int = CHUNK_CHARS):
    chunks, cur = [], ""
    for sent in split_sentences(text):
        # very long sentence without punctuation -> cut on spaces / commas
        while len(sent) > limit:
            cut = max(sent.rfind(",", 0, limit), sent.rfind(" ", 0, limit))
            cut = cut if cut > limit // 2 else limit
            piece, sent = sent[: cut + 1].strip(), sent[cut + 1:].strip()
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(piece)
        if len(cur) + len(sent) + 1 > limit and cur:
            chunks.append(cur)
            cur = sent
        else:
            cur = f"{cur}\n{sent}" if cur else sent
    if cur:
        chunks.append(cur)
    return chunks


# ---------------------------------------------------------------- synthesis
async def synth_chunk(text, voice, rate, pitch, volume):
    last_err = None
    for attempt in range(MAX_RETRIES):
        try:
            com = edge_tts.Communicate(
                text, voice, rate=rate, pitch=pitch, volume=volume,
                boundary="SentenceBoundary",
            )
            audio = bytearray()
            marks = []
            async for item in com.stream():
                if item["type"] == "audio":
                    audio.extend(item["data"])
                elif item["type"] in ("SentenceBoundary", "WordBoundary"):
                    marks.append({
                        "start": item["offset"] / 1e7,
                        "end": (item["offset"] + item["duration"]) / 1e7,
                        "text": item["text"],
                    })
            if not audio:
                raise RuntimeError("Empty audio received")
            return bytes(audio), marks
        except Exception as e:  # network hiccup -> retry
            last_err = e
            await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"TTS failed: {last_err}")


async def synth_all(job_id, chunks, voice):
    sem = asyncio.Semaphore(PARALLEL)
    results = [None] * len(chunks)

    async def worker(i, c):
        async with sem:
            results[i] = await synth_chunk(c["text"], voice, c["rate"], c["pitch"], c["volume"])
            with JOBS_LOCK:
                JOBS[job_id]["done"] += 1

    await asyncio.gather(*(worker(i, c) for i, c in enumerate(chunks)))
    return results


def build_chunks(text, mood, base, custom):
    """Split text by mood tags, then into size-limited chunks, each with its
    own rate/pitch/volume = user's sliders + mood settings."""
    default = resolve_mood(mood, custom) or resolve_mood("normal", {})
    chunks = []
    for p, part in split_by_mood(text, default, custom):
        rate = pct(base["rate"] + p["rate"], -50, 100) + "%"
        pitch = pct(base["pitch"] + p["pitch"], -50, 50) + "Hz"
        volume = pct(base["volume"] + p["volume"], -50, 50) + "%"
        for c in make_chunks(part):
            chunks.append({"text": c, "mood": p["key"], "mood_label": p["label"],
                           "rate": rate, "pitch": pitch, "volume": volume})
    return chunks


def run_job(job_id, text, voice, mood, base, custom, lang="ta"):
    job = JOBS[job_id]
    try:
        chunks = build_chunks(text, mood, base, custom)
        if not chunks:
            raise ValueError(msg("only_tags", lang))
        job["total"] = len(chunks)
        results = asyncio.run(synth_all(job_id, chunks, voice))

        audio = bytearray()
        segments = []
        offset = 0.0
        for (data, marks), c in zip(results, chunks):
            if marks:
                for m in marks:
                    segments.append({"start": round(offset + m["start"], 3),
                                     "end": round(offset + m["end"], 3),
                                     "text": m["text"], "mood": c["mood"],
                                     "mood_label": c["mood_label"]})
            else:
                segments.append({"start": round(offset, 3),
                                 "end": round(offset + len(data) / BYTES_PER_SECOND, 3),
                                 "text": c["text"], "mood": c["mood"],
                                 "mood_label": c["mood_label"]})
            audio.extend(data)
            offset += len(data) / BYTES_PER_SECOND

        path = os.path.join(OUT_DIR, f"{job_id}.mp3")
        with open(path, "wb") as f:
            f.write(audio)

        job.update(status="done", segments=segments,
                   duration=round(offset, 2), size=len(audio))
    except Exception as e:
        job.update(status="error",
                   error=str(e) if isinstance(e, ValueError) else msg("tts_failed", lang))
        print("TTS error:", e)


def cleanup_old_files():
    cutoff = time.time() - KEEP_FILES_HOURS * 3600
    for name in os.listdir(OUT_DIR):
        p = os.path.join(OUT_DIR, name)
        try:
            if os.path.getmtime(p) < cutoff:
                os.remove(p)
        except OSError:
            pass


def num(value, lo, hi):
    try:
        v = int(float(value))
    except (TypeError, ValueError):
        v = 0
    return max(lo, min(hi, v))


def pct(value, lo, hi):
    v = num(value, lo, hi)
    return f"{'+' if v >= 0 else ''}{v}"


# ---------------------------------------------------------------- routes
@app.get("/")
def index():
    return render_template("index.html", voices=VOICES, moods=MOODS)


@app.get("/api/voices")
def voices():
    return jsonify(VOICES)


@app.post("/api/convert")
def convert():
    data = request.get_json(silent=True) or {}
    lang = data.get("lang", "ta")
    text = clean_text(data.get("text", ""))
    if not text:
        return jsonify(error=msg("empty", lang)), 400
    voice = data.get("voice", "ta-IN-PallaviNeural")
    if voice not in VOICE_IDS:
        voice = "ta-IN-PallaviNeural"
    mood = str(data.get("mood") or "normal")[:80]
    custom = data.get("custom_moods") or {}
    if not isinstance(custom, dict):
        custom = {}
    custom = {str(k)[:80]: v for k, v in list(custom.items())[:100] if isinstance(v, dict)}
    base = {"rate": num(data.get("rate"), -50, 100),
            "pitch": num(data.get("pitch"), -50, 50),
            "volume": num(data.get("volume"), -50, 50)}

    cleanup_old_files()
    job_id = uuid.uuid4().hex
    with JOBS_LOCK:
        JOBS[job_id] = {"status": "working", "done": 0, "total": 0,
                        "voice": voice, "chars": len(text), "created": time.time()}
    threading.Thread(target=run_job,
                     args=(job_id, text, voice, mood, base, custom, lang),
                     daemon=True).start()
    return jsonify(job_id=job_id)


@app.post("/api/interpret")
def interpret():
    data = request.get_json(silent=True) or {}
    desc = str(data.get("text", "")).strip()[:80]
    result = interpret_mood(desc)
    if not result:
        return jsonify(error=msg("not_understood", data.get("lang", "ta"))), 400
    return jsonify(name=desc, **result)


@app.get("/api/status/<job_id>")
def status(job_id):
    job = JOBS.get(job_id)
    if not job:
        abort(404)
    return jsonify({k: v for k, v in job.items() if k != "created"})


@app.get("/api/audio/<job_id>")
def audio(job_id):
    if not re.fullmatch(r"[0-9a-f]{32}", job_id):
        abort(404)
    path = os.path.join(OUT_DIR, f"{job_id}.mp3")
    if not os.path.exists(path):
        abort(404)
    download = request.args.get("download") == "1"
    name = request.args.get("name") or "tamil-tts"
    name = re.sub(r"[^\w\-]+", "_", name)[:60] or "tamil-tts"
    return send_file(path, mimetype="audio/mpeg", as_attachment=download,
                     download_name=f"{name}.mp3", conditional=True)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n  Tamil TTS running ->  http://127.0.0.1:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
