# தமிழ் குரல் — Tamil Text to Speech

A free Tamil text-to-speech website built with open-source tools: Flask and [edge-tts](https://github.com/rany2/edge-tts).
It uses Microsoft's free neural Tamil voices, so you don't need an API key or a payment.

## Features
- No length limit on text. Long text is split by sentence, converted 4 parts at a time, then joined into one MP3.
- 8 natural neural Tamil voices: India, Sri Lanka, Malaysia and Singapore, each with a male and a female voice.
- Speed, pitch and volume controls.
- **Moods:** pick a default mood, or put tags in the text to change the mood partway through, e.g.
  `[மகிழ்ச்சி] இன்று நல்ல நாள்! [சோகம்] ஆனால் அவன் வரவில்லை.`
  Moods: இயல்பு/normal, மகிழ்ச்சி/happy, உற்சாகம்/excited, சோகம்/sad, கோபம்/angry, பயம்/fear,
  அமைதி/calm, மென்மை/soft, கதை/story, செய்தி/news. A tag applies until the next tag.
  Moods change the voice's speed, pitch and loudness. They are tuned settings, not acted emotion.
- **Typed moods:** type how the voice should sound in Tamil, Tanglish or English and press Apply,
  e.g. `ரொம்ப கோபமா வேகமா`, `மெதுவா சோகமா`, `thatha maadhiri`, `soft romantic`, `villain deep voice`.
  The site shows what it understood, lets you adjust the settings, and plays a test clip ("கேட்டுப் பார்").
  Typed moods also work as tags inside the text, e.g. `[konjam happy]`. Saved moods stay in this browser.
  The site understands typed moods by matching keywords (the list is `MOOD_WORDS` in `app.py`), not with an AI.
- Full preview: an audio player, the full text with the current sentence highlighted, click a sentence to play from there, and 0.75×–2× playback speed.
- MP3 download with your own file name.
- Website language: Tamil or English (the switch is at the top right, and your choice is remembered). The voice always speaks Tamil.
- Load text from a `.txt` file, dark and light themes, and works on mobile.

## Run
```
pip install -r requirements.txt
python app.py
```
Then open http://127.0.0.1:5000 (or double-click `start.bat` on Windows).

Generated MP3s are kept in `outputs/` and deleted automatically after 24 hours.
**Note:** you need an internet connection, because the voices come from the Edge online service.
