import asyncio
import json
import os
import re
import edge_tts
from mutagen.mp3 import MP3

ENABLE_DUBS = os.getenv("ENABLE_DUBS", "0") == "1"

VOICE_MAP = {
    "hi": {
        "Narrator": ("hi-IN-MadhurNeural", "-2%", "-2Hz"),
        "Heroine":  ("hi-IN-SwaraNeural", "+3%", "+2Hz"),
        "Hero":     ("hi-IN-MadhurNeural", "+4%", "+6Hz"),
        "Elder":    ("hi-IN-MadhurNeural", "-12%", "-18Hz"),
        "Villain":  ("hi-IN-MadhurNeural", "+5%", "-15Hz"),
        "Friend":   ("hi-IN-SwaraNeural", "+7%", "+8Hz"),
        "Child":    ("hi-IN-SwaraNeural", "+10%", "+24Hz"),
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

TYPO_FIXES = {
    "मंगाल": "बंगाल",
    "यूडीजीई": "जज",
}

HINDI_ONES = {
    0: "शून्य", 1: "एक", 2: "दो", 3: "तीन", 4: "चार", 5: "पाँच", 6: "छह", 7: "सात", 8: "आठ", 9: "नौ",
    10: "दस", 11: "ग्यारह", 12: "बारह", 13: "तेरह", 14: "चौदह", 15: "पंद्रह", 16: "सोलह", 17: "सत्रह", 18: "अठारह", 19: "उन्नीस",
    20: "बीस", 21: "इक्कीस", 22: "बाईस", 23: "तेईस", 24: "चौबीस", 25: "पच्चीस", 26: "छब्बीस", 27: "सत्ताईस", 28: "अट्ठाईस", 29: "उनतीस",
    30: "तीस", 31: "इकतीस", 32: "बत्तीस", 33: "तैंतीस", 34: "चौंतीस", 35: "पैंतीस", 36: "छत्तीस", 37: "सैंतीस", 38: "अड़तीस", 39: "उनतालीस",
    40: "चालीस", 41: "इकतालीस", 42: "बयालीस", 43: "तैंतालीस", 44: "चवालीस", 45: "पैंतालीस", 46: "छियालीस", 47: "सैंतालीस", 48: "अड़तालीस", 49: "उनचास",
    50: "पचास", 51: "इक्यावन", 52: "बावन", 53: "तिरेपन", 54: "चौवन", 55: "पचपन", 56: "छप्पन", 57: "सत्तावन", 58: "अट्ठावन", 59: "उनसठ",
    60: "साठ", 61: "इकसठ", 62: "बासठ", 63: "तिरेसठ", 64: "चौंसठ", 65: "पैंसठ", 66: "छियासठ", 67: "सड़सठ", 68: "अड़सठ", 69: "उनहत्तर",
    70: "सत्तर", 71: "इकहत्तर", 72: "बहत्तर", 73: "तिहत्तर", 74: "चौहत्तर", 75: "पचहत्तर", 76: "छिहत्तर", 77: "सतहत्तर", 78: "अठहत्तर", 79: "उन्यासी",
    80: "अस्सी", 81: "इक्यासी", 82: "बयासी", 83: "तिरासी", 84: "चौरासी", 85: "पचासी", 86: "छियासी", 87: "सत्तासी", 88: "अट्ठासी", 89: "नवासी",
    90: "नब्बे", 91: "इक्यानवे", 92: "बानवे", 93: "तिरानवे", 94: "चौरानवे", 95: "पचानवे", 96: "छियानवे", 97: "सत्तानवे", 98: "अट्ठानवे", 99: "निन्यानवे",
}

def num_to_hindi(n: int) -> str:
    if n < 0:
        return num_to_hindi(abs(n))
    if n < 100:
        return HINDI_ONES.get(n, str(n))
    if n < 1000:
        h, rem = divmod(n, 100)
        base = f"{HINDI_ONES[h]} सौ"
        return f"{base} {num_to_hindi(rem)}" if rem else base
    if n < 100000:
        th, rem = divmod(n, 1000)
        base = f"{num_to_hindi(th)} हजार"
        return f"{base} {num_to_hindi(rem)}" if rem else base
    if n < 10000000:
        lk, rem = divmod(n, 100000)
        base = f"{num_to_hindi(lk)} लाख"
        return f"{base} {num_to_hindi(rem)}" if rem else base
    cr, rem = divmod(n, 10000000)
    base = f"{num_to_hindi(cr)} करोड़"
    return f"{base} {num_to_hindi(rem)}" if rem else base

def clean_hindi_tts(text: str) -> str:
    text = re.sub(r"₹\s*0+(?!\d)", "हजारों रुपये", text or "")
    text = re.sub(r"(?<!\d)00+(?!\d)", "पाँच सौ", text)
    out = text or ""
    for bad, good in TYPO_FIXES.items():
        out = out.replace(bad, good)

    # Remove stage directions & English words
    out = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", out)
    out = re.sub(r"[A-Za-z]+", " ", out)

    # Convert ₹ amounts (e.g., ₹50,000 -> पचास हजार रुपये)
    def repl_rupee(m):
        digits = re.sub(r"[^\d]", "", m.group(1))
        return f" {num_to_hindi(int(digits))} रुपये " if (digits and int(digits) > 0) else " पूरे पैसे "
    out = re.sub(r"₹\s*([\d,]+)", repl_rupee, out)

    # Convert standalone numbers (e.g., 500 -> पाँच सौ)
    def repl_num(m):
        digits = re.sub(r"[^\d]", "", m.group(0))
        if not digits:
            return ""
        val = int(digits)
        return f" {num_to_hindi(val)} " if val <= 99999999 else " कई "
    out = re.sub(r"\b[\d,]+\b", repl_num, out)

    # Strip leftover currency symbols or trailing filler words like 'हम्म'
    out = out.replace("₹", " रुपये ")
    out = re.sub(r"[\s,।?!\-]+(हम्म+|आह+|उफ़+|हूँ+)[\s।?!\-]*$", "।", out)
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
            voice, rate, pitch = VOICE_MAP[lang].get(speaker, VOICE_MAP[lang]["Heroine"])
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
