import asyncio
import json
import os
import re
import edge_tts
from mutagen.mp3 import MP3

ENABLE_DUBS = os.getenv("ENABLE_DUBS", "0") == "1"

VOICE_MAP = {
    "hi": {
        "Narrator": ("hi-IN-MadhurNeural", "+0%", "-2Hz"),
        "Heroine":  ("hi-IN-SwaraNeural", "+3%", "+2Hz"),
        "Elder":    ("hi-IN-MadhurNeural", "-10%", "-18Hz"),
        "Villain":  ("hi-IN-MadhurNeural", "+5%", "-14Hz"),
    },
    "en": {
        "Narrator": ("en-US-ChristopherNeural", "+0%", "+0Hz"),
        "Heroine":  ("en-US-JennyNeural", "+3%", "+0Hz"),
        "Elder":    ("en-US-AriaNeural", "-8%", "+0Hz"),
        "Villain":  ("en-US-GuyNeural", "+5%", "+0Hz"),
    },
    "es": {
        "Narrator": ("es-MX-JorgeNeural", "+0%", "+0Hz"),
        "Heroine":  ("es-MX-DaliaNeural", "+3%", "+0Hz"),
        "Elder":    ("es-ES-ElviraNeural", "-8%", "+0Hz"),
        "Villain":  ("es-ES-AlvaroNeural", "+5%", "+0Hz"),
    },
}

TYPO_FIXES = {"मंगाल": "बंगाल"}

def clean_hindi_tts(text: str) -> str:
    out = text or ""
    for bad, good in TYPO_FIXES.items():
        out = out.replace(bad, good)
    out = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", out)
    out = re.sub(r"[A-Za-z]+", " ", out)
    out = re.sub(r"\s+", " ", out).strip()
    return out or "हाँ, बात तो सुनो।"

async def synthesize_with_words(text: str, voice: str, rate: str, pitch: str,
                                mp3_path: str, words_path: str | None = None,
                                retries: int = 5) -> float:
    os.makedirs(os.path.dirname(mp3_path), exist_ok=True)
    if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 1000:
        if words_path is None or os.path.exists(words_path):
            return round(MP3(mp3_path).info.length, 2)

    for attempt in range(1, retries + 1):
        try:
            comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
            words = []
            with open(mp3_path, "wb") as audio_file:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        audio_file.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary" and words_path:
                        words.append({
                            "text": chunk["text"],
                            "start": round(chunk["offset"] / 10_000_000, 3),
                            "end": round((chunk["offset"] + chunk["duration"]) / 10_000_000, 3),
                        })
            if words_path:
                with open(words_path, "w", encoding="utf-8") as wf:
                    json.dump(words, wf, ensure_ascii=False)
            await asyncio.sleep(0.25)
            return round(MP3(mp3_path).info.length, 2)
        except Exception as e:
            print(f"  [Retry {attempt}/{retries}] {mp3_path}: {e}")
            await asyncio.sleep(2 * attempt)
    raise RuntimeError(f"Failed TTS for {mp3_path}")

async def main() -> None:
    with open("output/current_script.json", "r", encoding="utf-8") as f:
        script = json.load(f)

    manifest = {
        "hindi_title": script["hindi_title"],
        "english_title": script["english_title"],
        "thumbnail_hindi_text": script["thumbnail_hindi_text"],
        "pinned_comment_hindi": script["pinned_comment_hindi"],
        "pinned_comment_english": script["pinned_comment_english"],
        "scenes": [],
    }

    langs = [("hi", "hindi_dialogue")]
    if ENABLE_DUBS:
        langs += [("en", "english_dialogue"), ("es", "spanish_dialogue")]

    scenes = script["scenes"]
    for scene in scenes:
        num = scene["scene_number"]
        speaker = scene.get("speaker", "Heroine")
        if speaker not in VOICE_MAP["hi"]:
            speaker = "Heroine"

        hi_text = clean_hindi_tts(scene["hindi_dialogue"])
        scene_rec = {
            "scene_number": num,
            "act": scene["act"],
            "speaker": speaker,
            "emotion": scene["emotion"],
            "setting": scene.get("setting", "room"),
            "action": scene.get("action", "talk"),
            "hindi_dialogue": hi_text,
            "english_dialogue": scene.get("english_dialogue", ""),
            "spanish_dialogue": scene.get("spanish_dialogue", ""),
            "audio": {},
        }

        for lang, key in langs:
            voice, rate, pitch = VOICE_MAP[lang][speaker]
            mp3_path = f"output/audio/{lang}/scene_{num:02d}.mp3"
            words_path = f"output/audio/hi/scene_{num:02d}.words.json" if lang == "hi" else None
            txt = hi_text if lang == "hi" else scene_rec[key]
            dur = await synthesize_with_words(txt, voice, rate, pitch, mp3_path, words_path)
            entry = {"file": mp3_path, "duration": dur}
            if words_path:
                entry["words"] = words_path
            scene_rec["audio"][lang] = entry

        manifest["scenes"].append(scene_rec)
        if num % 5 == 0 or num == len(scenes):
            print(f"  Audio {num:02d}/{len(scenes)} ({scene_rec['audio']['hi']['duration']}s | {speaker})")

    with open("output/audio_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    mins = sum(s["audio"]["hi"]["duration"] for s in manifest["scenes"]) / 60.0
    print(f"SUCCESS: Hindi audio ready ({mins:.2f} min)")

if __name__ == "__main__":
    asyncio.run(main())
