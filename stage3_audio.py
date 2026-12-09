import os
for d in ["output/audio/hi", "output/audio/en", "output/audio/es"]:
    os.makedirs(d, exist_ok=True)
import os
import json
import asyncio
import edge_tts
from mutagen.mp3 import MP3

# Clean, reliable neural voices with safe rate adjustments
VOICE_MAP = {
    "hi": {
        "Narrator": ("hi-IN-MadhurNeural", "+0%"),
        "Heroine":  ("hi-IN-SwaraNeural", "+3%"),
        "Elder":    ("hi-IN-SwaraNeural", "-8%"),
        "Villain":  ("hi-IN-MadhurNeural", "+6%"),
    },
    "en": {
        "Narrator": ("en-US-ChristopherNeural", "+0%"),
        "Heroine":  ("en-US-JennyNeural", "+3%"),
        "Elder":    ("en-US-AriaNeural", "-8%"),
        "Villain":  ("en-US-GuyNeural", "+6%"),
    },
    "es": {
        "Narrator": ("es-MX-JorgeNeural", "+0%"),
        "Heroine":  ("es-MX-DaliaNeural", "+3%"),
        "Elder":    ("es-ES-ElviraNeural", "-8%"),
        "Villain":  ("es-ES-AlvaroNeural", "+6%"),
    }
}

async def generate_clip_with_retry(text, voice, rate, filepath, retries=5):
    # Skip if already generated in a previous run
    if os.path.exists(filepath) and os.path.getsize(filepath) > 1000:
        audio = MP3(filepath)
        return round(audio.info.length, 2)

    for attempt in range(1, retries + 1):
        try:
            communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
            await communicate.save(filepath)
            audio = MP3(filepath)
            await asyncio.sleep(0.3)  # Gentle pause to prevent rate-limiting
            return round(audio.info.length, 2)
        except Exception as e:
            print(f"    [Retry {attempt}/{retries}] {filepath} hiccup: {e}")
            await asyncio.sleep(2 * attempt)
    raise RuntimeError(f"Failed to generate {filepath} after {retries} attempts.")

async def main():
    with open("output/current_script.json", "r", encoding="utf-8") as f:
        script = json.load(f)

    manifest = {
        "hindi_title": script["hindi_title"],
        "english_title": script["english_title"],
        "thumbnail_hindi_text": script["thumbnail_hindi_text"],
        "pinned_comment_hindi": script["pinned_comment_hindi"],
        "pinned_comment_english": script["pinned_comment_english"],
        "scenes": []
    }

    total_scenes = len(script["scenes"])
    print(f"Generating multi-voice audio for {total_scenes} scenes across 3 languages (with retry protection)...")

    for scene in script["scenes"]:
        num = scene["scene_number"]
        speaker = scene.get("speaker", "Narrator")
        if speaker not in VOICE_MAP["hi"]:
            speaker = "Narrator"

        scene_record = {
            "scene_number": num,
            "act": scene["act"],
            "speaker": speaker,
            "emotion": scene["emotion"],
            "visual_prompt": scene["visual_prompt"],
            "hindi_dialogue": scene["hindi_dialogue"],
            "english_dialogue": scene["english_dialogue"],
            "spanish_dialogue": scene["spanish_dialogue"],
            "audio": {}
        }

        for lang, text_key in [("hi", "hindi_dialogue"), ("en", "english_dialogue"), ("es", "spanish_dialogue")]:
            voice, rate = VOICE_MAP[lang][speaker]
            filepath = f"output/audio/{lang}/scene_{num:02d}.mp3"
            duration = await generate_clip_with_retry(scene[text_key], voice, rate, filepath)
            scene_record["audio"][lang] = {
                "file": filepath,
                "duration": duration
            }

        manifest["scenes"].append(scene_record)
        if num % 5 == 0 or num == total_scenes:
            print(f"  Completed Scene {num}/{total_scenes} (Hindi duration: {scene_record['audio']['hi']['duration']}s)")

    with open("output/audio_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    total_hi_sec = sum(s["audio"]["hi"]["duration"] for s in manifest["scenes"])
    print(f"\nSUCCESS! Total Hindi Video Length: {round(total_hi_sec / 60, 2)} minutes ({round(total_hi_sec, 1)} seconds).")

if __name__ == "__main__":
    asyncio.run(main())
