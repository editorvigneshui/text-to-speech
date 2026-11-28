const $ = (id) => document.getElementById(id);
const textEl = $("text"), audio = $("audio");
let currentJob = null, segments = [], spans = [], activeIdx = -1;
const MOOD = Object.fromEntries((window.MOODS || []).map((m) => [m.id, m]));

// =====================================================================
// Interface language (Tamil / English)
// =====================================================================
const STR = {
  ta: {
    title: "தமிழ் குரல்",
    subtitle: "Tamil Text to Speech · இலவசம் · வரம்பற்ற உரை",
    h1: "1. உரையை உள்ளிடவும்",
    txtFile: "📄 .txt கோப்பு", sample: "மாதிரி", clear: "அழி",
    textPh: "இங்கே தமிழ் உரையை தட்டச்சு செய்யவும் அல்லது ஒட்டவும்... (எந்த நீளமும் சரி)",
    addMood: "மனநிலை சேர் (cursor இருக்கும் இடத்தில்):",
    tagHint: "உதாரணம்: <code>[மகிழ்ச்சி] இன்று நல்ல நாள்! [சோகம்] ஆனால் அவன் வரவில்லை.</code> — ஒரு tag அடுத்த tag வரும் வரை உள்ள எல்லா உரைக்கும் பொருந்தும்.",
    customH: "✨ உங்கள் மனநிலையை தட்டச்சு செய்யவும்",
    customHint: "எப்படி பேச வேண்டும் என்று எழுதி <b>Apply</b> அழுத்தவும் — தமிழ், Tanglish, English எதுவும் சரி. உதா: <code>ரொம்ப கோபமா வேகமா</code> <code>மெதுவா சோகமா</code> <code>thatha maadhiri</code> <code>soft romantic</code> <code>villain deep voice</code>",
    customPh: "உதா: கொஞ்சம் சந்தோஷமா, கதை சொல்ற மாதிரி",
    understood: "புரிந்தது:", speed: "வேகம்", pitch: "சுருதி", volume: "ஒலி அளவு",
    test: "🔊 கேட்டுப் பார்", insertTag: "➕ உரையில் tag ஆக சேர்",
    setDefault: "✓ முழு உரைக்கும் இயல்பு மனநிலையாக அமைக்கப்பட்டது",
    h2: "2. குரல் அமைப்புகள்", voice: "குரல் (Voice)", defMood: "இயல்பு மனநிலை (Default mood)",
    speedL: "வேகம் (Speed)", pitchL: "சுருதி (Pitch)", volumeL: "ஒலி அளவு (Volume)",
    convert: "🔊 பேச்சாக மாற்று", converting: "⏳ மாற்றுகிறது...",
    preparing: "தயாராகிறது...", partDone: "பகுதி {d} / {t} முடிந்தது ({p}%)",
    h3: "3. முன்னோட்டம் & பதிவிறக்கம்", download: "⬇ MP3 பதிவிறக்கு",
    fullPreview: "முழு உரை முன்னோட்டம்", clickHint: "(வாக்கியத்தைக் கிளிக் செய்தால் அங்கிருந்து ஒலிக்கும்)",
    footer: "Open-source: Flask + edge-tts · Neural Tamil voices · API key தேவையில்லை",
    counts: "{c} எழுத்துகள் · {w} சொற்கள்", estSec: "≈ {n} வினாடி ஒலி", estMin: "≈ {n} நிமிடம் ஒலி",
    emptyText: "தயவுசெய்து உரையை உள்ளிடவும்.", error: "பிழை: ", remove: "நீக்கு",
    testSample: "வணக்கம்! இது நீங்கள் தேர்ந்தெடுத்த மனநிலையில் பேசும் குரல்.",
  },
  en: {
    title: "Tamil Voice",
    subtitle: "Tamil Text to Speech · Free · Unlimited text",
    h1: "1. Enter your text",
    txtFile: "📄 .txt file", sample: "Sample", clear: "Clear",
    textPh: "Type or paste Tamil text here... (any length)",
    addMood: "Add a mood (at the cursor):",
    tagHint: "Example: <code>[happy] இன்று நல்ல நாள்! [sad] ஆனால் அவன் வரவில்லை.</code> — a tag applies to all the text until the next tag.",
    customH: "✨ Type your own mood",
    customHint: "Describe how the voice should sound and press <b>Apply</b> — Tamil, Tanglish or English all work. E.g. <code>very angry and fast</code> <code>slow and sad</code> <code>like an old man</code> <code>soft romantic</code> <code>villain deep voice</code>",
    customPh: "E.g. a little happy, like telling a story",
    understood: "Understood:", speed: "Speed", pitch: "Pitch", volume: "Volume",
    test: "🔊 Listen", insertTag: "➕ Add as tag in text",
    setDefault: "✓ Set as the default mood for the whole text",
    h2: "2. Voice settings", voice: "Voice", defMood: "Default mood",
    speedL: "Speed", pitchL: "Pitch", volumeL: "Volume",
    convert: "🔊 Convert to speech", converting: "⏳ Converting...",
    preparing: "Preparing...", partDone: "Part {d} / {t} done ({p}%)",
    h3: "3. Preview & download", download: "⬇ Download MP3",
    fullPreview: "Full text preview", clickHint: "(click a sentence to play from there)",
    footer: "Open-source: Flask + edge-tts · Neural Tamil voices · No API key needed",
    counts: "{c} characters · {w} words", estSec: "≈ {n} sec of audio", estMin: "≈ {n} min of audio",
    emptyText: "Please enter some text.", error: "Error: ", remove: "Remove",
    testSample: "வணக்கம்! இது நீங்கள் தேர்ந்தெடுத்த மனநிலையில் பேசும் குரல்.",
  },
};
let LANG = "ta";
try { LANG = localStorage.getItem("lang") || "ta"; } catch {}
if (!STR[LANG]) LANG = "ta";

function t(key, vars = {}) {
  let s = STR[LANG][key] ?? STR.ta[key] ?? key;
  for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, v);
  return s;
}
const moodName = (id) => {
  const m = MOOD[id];
  return m ? `${m.emoji} ${LANG === "en" ? m.en : m.ta}` : null;
};

function applyLang() {
  document.documentElement.lang = LANG;
  document.title = LANG === "en" ? "Tamil Voice — Tamil Text to Speech" : "தமிழ் குரல் — Tamil Text to Speech";
  document.querySelectorAll("[data-i18n]").forEach((el) => (el.textContent = t(el.dataset.i18n)));
  document.querySelectorAll("[data-i18n-html]").forEach((el) => (el.innerHTML = t(el.dataset.i18nHtml)));
  document.querySelectorAll("[data-i18n-ph]").forEach((el) => (el.placeholder = t(el.dataset.i18nPh)));
  document.querySelectorAll(".lang-switch button").forEach((b) => b.classList.toggle("on", b.dataset.lang === LANG));
  document.querySelectorAll(".chip[data-mood]").forEach((b) => (b.textContent = moodName(b.dataset.mood)));
  document.querySelectorAll("#mood option:not([data-custom])").forEach((o) => (o.textContent = moodName(o.value)));
  document.querySelectorAll("#voice option").forEach((o) => (o.textContent = o.dataset[LANG]));
  document.querySelectorAll(".chip.custom .x").forEach((x) => (x.title = t("remove")));
  document.querySelectorAll("#karaoke .mood-tag[data-mood]").forEach((b) => {
    const n = moodName(b.dataset.mood); if (n) b.textContent = n;
  });
  if (lastMatched) renderMatched(lastMatched);
  updateCounts();
}
document.querySelectorAll(".lang-switch button").forEach((b) => {
  b.onclick = () => {
    LANG = b.dataset.lang;
    try { localStorage.setItem("lang", LANG); } catch {}
    applyLang();
  };
});

const SAMPLE = `[கதை] ஒரு ஊரில் ராமு என்ற சிறுவன் இருந்தான்.
[மகிழ்ச்சி] அன்று அவனுடைய பிறந்தநாள்! அவன் மிகவும் சந்தோஷமாக இருந்தான்.
[உற்சாகம்] அப்பா ஒரு புதிய சைக்கிள் வாங்கி வருவதாக சொன்னார்!
[சோகம்] ஆனால் மாலை வரை அப்பா வீட்டுக்கு வரவில்லை. ராமு கண்ணீருடன் காத்திருந்தான்.
[பயம்] திடீரென்று வெளியே ஒரு பெரிய சத்தம் கேட்டது. யார் அது?
[அமைதி] கதவைத் திறந்தால், அப்பா புன்னகையுடன் சைக்கிளுடன் நின்றார்.
[மென்மை] "பிறந்தநாள் வாழ்த்துக்கள் என் செல்லமே" என்று மெதுவாக சொன்னார்.`;

// =====================================================================
// Mood tags
// =====================================================================
let lastCursor = null;
textEl.addEventListener("blur", () => (lastCursor = [textEl.selectionStart, textEl.selectionEnd]));
function insertTag(name) {
  const tag = `[${name}] `;
  const [s, e] = lastCursor || [textEl.value.length, textEl.value.length];
  const before = textEl.value.slice(0, s);
  const pad = before && !/\s$/.test(before) ? " " : "";
  textEl.value = before + pad + tag + textEl.value.slice(e);
  const pos = s + pad.length + tag.length;
  textEl.focus();
  textEl.setSelectionRange(pos, pos);
  updateCounts();
}
// built-in chip inserts the tag in the current interface language
document.querySelectorAll(".chip[data-mood]").forEach((btn) => {
  btn.onclick = () => insertTag(LANG === "en" ? btn.dataset.mood : MOOD[btn.dataset.mood].ta);
});

// ---------- typed custom moods (saved in this browser)
let customMoods = {};
try { customMoods = JSON.parse(localStorage.getItem("customMoods") || "{}"); } catch {}
let activeCustom = null, lastMatched = null;
const saveCustom = () => { try { localStorage.setItem("customMoods", JSON.stringify(customMoods)); } catch {} };

function renderCustom() {
  const box = $("customChips");
  box.innerHTML = "";
  const sel = $("mood");
  sel.querySelectorAll("option[data-custom]").forEach((o) => o.remove());
  Object.keys(customMoods).forEach((name) => {
    const chip = document.createElement("button");
    chip.type = "button"; chip.className = "chip custom"; chip.title = `[${name}]`;
    chip.textContent = `✨ ${name}`;
    const x = document.createElement("span");
    x.className = "x"; x.textContent = "×"; x.title = t("remove");
    x.onclick = (ev) => {
      ev.stopPropagation();
      delete customMoods[name]; saveCustom();
      if (sel.value === name) sel.value = "normal";
      renderCustom();
    };
    chip.appendChild(x);
    chip.onclick = () => insertTag(name);
    box.appendChild(chip);

    const opt = document.createElement("option");
    opt.value = name; opt.dataset.custom = "1"; opt.textContent = `✨ ${name}`;
    sel.appendChild(opt);
  });
}
renderCustom();

function showCustomSliders(name) {
  const c = customMoods[name];
  [["cmRate", "rate", "%"], ["cmPitch", "pitch", "Hz"], ["cmVolume", "volume", "%"]].forEach(([id, key, unit]) => {
    const el = $(id), out = $(id + "Val");
    el.value = c[key];
    const show = () => (out.textContent = (el.value > 0 ? "+" : "") + el.value + unit);
    show();
    el.oninput = () => { c[key] = parseInt(el.value, 10); show(); saveCustom(); };
  });
}

function renderMatched(list) {
  $("moodMatched").innerHTML = "";
  list.forEach((m) => {
    const s = document.createElement("span");
    s.textContent = `${m.emoji} ${LANG === "en" ? m.en : m.ta}`;
    $("moodMatched").appendChild(s);
  });
}

$("applyMood").onclick = async () => {
  const desc = $("customMood").value.trim();
  $("moodError").classList.add("hidden");
  if (!desc) { $("customMood").focus(); return; }
  try {
    const res = await fetch("/api/interpret", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: desc, lang: LANG }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    customMoods[desc] = { rate: data.rate, pitch: data.pitch, volume: data.volume };
    saveCustom(); renderCustom();
    activeCustom = desc;
    $("mood").value = desc;
    lastMatched = data.matched;
    renderMatched(lastMatched);
    showCustomSliders(desc);
    $("moodResult").classList.remove("hidden");
  } catch (err) {
    $("moodError").textContent = err.message;
    $("moodError").classList.remove("hidden");
    $("moodResult").classList.add("hidden");
  }
};
$("customMood").addEventListener("keydown", (e) => { if (e.key === "Enter") $("applyMood").click(); });
$("insertMood").onclick = () => activeCustom && insertTag(activeCustom);

const testAudio = new Audio();
$("testMood").onclick = async () => {
  if (!activeCustom) return;
  const btn = $("testMood");
  const first = textEl.value.replace(/\[[^\[\]\n]{1,80}\]/g, " ").trim().split(/(?<=[.!?])\s+|\n+/)[0];
  const sample = (first && first.length < 200 ? first : "") || t("testSample");
  btn.disabled = true; btn.textContent = "⏳ ...";
  try {
    const res = await fetch("/api/convert", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: sample, voice: $("voice").value, mood: activeCustom, lang: LANG,
        custom_moods: customMoods, rate: $("rate").value, pitch: $("pitch").value, volume: $("volume").value }),
    });
    const { job_id } = await res.json();
    for (let i = 0; i < 60; i++) {
      await new Promise((r) => setTimeout(r, 500));
      const s = await (await fetch(`/api/status/${job_id}`)).json();
      if (s.status === "error") throw new Error(s.error);
      if (s.status === "done") { testAudio.src = `/api/audio/${job_id}`; await testAudio.play(); break; }
    }
  } catch (err) {
    $("moodError").textContent = t("error") + err.message; $("moodError").classList.remove("hidden");
  } finally {
    btn.disabled = false; btn.textContent = t("test");
  }
};

// =====================================================================
// Theme, counts, input helpers
// =====================================================================
const savedTheme = (() => { try { return localStorage.getItem("theme"); } catch { return null; } })();
if (savedTheme) document.documentElement.dataset.theme = savedTheme;
else if (matchMedia("(prefers-color-scheme: dark)").matches) document.documentElement.dataset.theme = "dark";
$("themeBtn").onclick = () => {
  const th = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = th;
  try { localStorage.setItem("theme", th); } catch {}
};

function updateCounts() {
  const txt = textEl.value;
  const plain = txt.replace(/\[[^\[\]\n]{1,80}\]/g, " ").trim();
  const words = plain ? plain.split(/\s+/).length : 0;
  $("counts").textContent = t("counts", { c: txt.length.toLocaleString(), w: words.toLocaleString() });
  const mins = words / 110; // approx. Tamil speaking rate
  $("estimate").textContent = !words ? "" :
    mins < 1 ? t("estSec", { n: Math.max(1, Math.round(mins * 60)) }) : t("estMin", { n: mins.toFixed(1) });
  try { localStorage.setItem("draft", txt); } catch {}
}
textEl.addEventListener("input", updateCounts);
try { textEl.value = localStorage.getItem("draft") || ""; } catch {}

$("sampleBtn").onclick = () => { textEl.value = SAMPLE; updateCounts(); };
$("clearBtn").onclick = () => { textEl.value = ""; updateCounts(); textEl.focus(); };
$("fileInput").onchange = async (e) => {
  const f = e.target.files[0];
  if (!f) return;
  textEl.value = await f.text();
  $("fileName").value = f.name.replace(/\.[^.]+$/, "");
  updateCounts();
  e.target.value = "";
};

[["rate", "%"], ["pitch", "Hz"], ["volume", "%"]].forEach(([id, unit]) => {
  const el = $(id), out = $(id + "Val");
  const show = () => out.textContent = (el.value > 0 ? "+" : "") + el.value + unit;
  el.addEventListener("input", show); show();
});

applyLang();

// =====================================================================
// Convert
// =====================================================================
function showError(msg) { $("error").textContent = msg; $("error").classList.remove("hidden"); }

$("convertBtn").onclick = async () => {
  const text = textEl.value.trim();
  $("error").classList.add("hidden");
  if (!text) return showError(t("emptyText"));

  const btn = $("convertBtn");
  btn.disabled = true; btn.textContent = t("converting");
  $("progress").classList.remove("hidden");
  $("barFill").style.width = "3%";
  $("progressText").textContent = t("preparing");

  try {
    const res = await fetch("/api/convert", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text, voice: $("voice").value, mood: $("mood").value, custom_moods: customMoods, lang: LANG,
        rate: $("rate").value, pitch: $("pitch").value, volume: $("volume").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Server error");
    await poll(data.job_id);
  } catch (err) {
    showError(t("error") + err.message);
  } finally {
    btn.disabled = false; btn.textContent = t("convert");
    setTimeout(() => $("progress").classList.add("hidden"), 800);
  }
};

async function poll(jobId) {
  while (true) {
    await new Promise((r) => setTimeout(r, 700));
    const res = await fetch(`/api/status/${jobId}`);
    if (!res.ok) throw new Error("Job not found");
    const s = await res.json();
    const p = s.total ? Math.max(3, Math.round((s.done / s.total) * 100)) : 3;
    $("barFill").style.width = p + "%";
    $("progressText").textContent = s.total ? t("partDone", { d: s.done, t: s.total, p }) : t("preparing");
    if (s.status === "error") throw new Error(s.error);
    if (s.status === "done") { showPreview(jobId, s); return; }
  }
}

// =====================================================================
// Preview
// =====================================================================
function fmt(sec) {
  if (!isFinite(sec)) return "0:00";
  sec = Math.floor(sec);
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(s).padStart(2, "0");
}

function showPreview(jobId, s) {
  currentJob = jobId;
  segments = s.segments || [];
  audio.src = `/api/audio/${jobId}`;
  audio.playbackRate = parseFloat($("playSpeed").value);
  $("info").textContent = `${fmt(s.duration)} · ${(s.size / 1048576).toFixed(2)} MB · MP3`;
  updateDownload();

  const box = $("karaoke");
  box.innerHTML = "";
  let lastMood = null;
  spans = segments.map((seg) => {
    if (seg.mood && seg.mood !== lastMood) {
      if (!(lastMood === null && seg.mood === "normal")) {
        const badge = document.createElement("span");
        badge.className = "mood-tag";
        if (MOOD[seg.mood]) badge.dataset.mood = seg.mood;
        badge.textContent = moodName(seg.mood) || seg.mood_label || seg.mood;
        box.appendChild(badge);
      }
      lastMood = seg.mood;
    }
    const sp = document.createElement("span");
    sp.textContent = seg.text + " ";
    sp.onclick = () => { audio.currentTime = seg.start; audio.play(); };
    box.appendChild(sp);
    return sp;
  });
  activeIdx = -1;
  $("previewCard").classList.remove("hidden");
  $("previewCard").scrollIntoView({ behavior: "smooth", block: "start" });
  audio.play().catch(() => {});
}

function updateDownload() {
  if (!currentJob) return;
  const name = encodeURIComponent($("fileName").value.trim() || "tamil-tts");
  $("downloadBtn").href = `/api/audio/${currentJob}?download=1&name=${name}`;
}
$("fileName").addEventListener("input", updateDownload);

$("playBtn").onclick = () => (audio.paused ? audio.play() : audio.pause());
audio.onplay = () => ($("playBtn").textContent = "❚❚");
audio.onpause = audio.onended = () => ($("playBtn").textContent = "▶");
audio.onloadedmetadata = () => ($("dur").textContent = fmt(audio.duration));
$("playSpeed").onchange = (e) => (audio.playbackRate = parseFloat(e.target.value));

let seeking = false;
$("seek").addEventListener("input", () => {
  seeking = true;
  $("cur").textContent = fmt((($("seek").value / 1000) * audio.duration) || 0);
});
$("seek").addEventListener("change", () => {
  audio.currentTime = ($("seek").value / 1000) * audio.duration;
  seeking = false;
});

audio.ontimeupdate = () => {
  const tm = audio.currentTime;
  if (!seeking && audio.duration) {
    $("seek").value = (tm / audio.duration) * 1000;
    $("cur").textContent = fmt(tm);
  }
  let idx = -1;
  for (let i = 0; i < segments.length; i++) {
    if (segments[i].start <= tm + 0.05) idx = i; else break;
  }
  if (idx !== activeIdx) {
    if (spans[activeIdx]) spans[activeIdx].classList.remove("active");
    if (spans[idx]) {
      spans[idx].classList.add("active");
      const box = $("karaoke"), sp = spans[idx];
      const top = sp.offsetTop - box.offsetTop;
      if (top < box.scrollTop || top > box.scrollTop + box.clientHeight - 40)
        box.scrollTo({ top: top - 60, behavior: "smooth" });
    }
    activeIdx = idx;
  }
};
