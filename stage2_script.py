import json
import os
import random
import time
from typing import Literal
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

if os.path.exists(".env"):
    with open(".env", "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("GEMINI_API_KEY="):
                os.environ["GEMINI_API_KEY"] = line.strip().split("=", 1)[1].strip('"')

client = genai.Client()

class Scene(BaseModel):
    scene_number: int
    act: Literal["Act 1 Hook", "Act 2 Struggle", "Act 3 Crisis", "Act 4 Karma"]
    speaker: Literal["Heroine", "Elder", "Villain", "Narrator"]
    emotion: Literal["warm", "sad", "angry", "laugh"]
    setting: Literal["room", "lane", "office"]
    action: Literal["talk", "walk", "laugh", "cry"]
    hindi_dialogue: str = Field(description="Natural spoken Hindi in Devanagari (14-22 words), zero Latin letters")
    english_dialogue: str = Field(description="Short English subtitle translation")
    spanish_dialogue: str = Field(description="Short Spanish subtitle translation")

class StoryScript(BaseModel):
    hindi_title: str
    english_title: str
    thumbnail_hindi_text: str
    pinned_comment_hindi: str
    pinned_comment_english: str
    planted_clue_scene: int = Field(description="Scene number between 2 and 12 where a bill, receipt, or clue is planted")
    character_bible: str
    scenes: list[Scene] = Field(description="Exactly 40 scenes")

if os.path.exists("output/current_topic.json"):
    with open("output/current_topic.json", "r", encoding="utf-8") as f:
        combo = json.load(f)
else:
    with open("topics.json", "r", encoding="utf-8") as f:
        topics = json.load(f)
    hist = []
    if os.path.exists("history.json"):
        with open("history.json", "r", encoding="utf-8") as hf:
            raw_hist = json.load(hf)
            hist = raw_hist if isinstance(raw_hist, list) else raw_hist.get("runs", [])
    recent = {(h.get("genre"), h.get("hook")) for h in hist[-5:] if isinstance(h, dict)}
    candidates = [
        {
            "genre": g["name"],
            "hook": h,
            "hero": random.choice(g["heroes"]),
            "conflict": random.choice(g["conflicts"]),
            "climax": random.choice(g["climaxes"]),
        }
        for g in topics["genres"]
        for h in g["hooks"]
        if (g["name"], h) not in recent
    ]
    if not candidates:
        g = random.choice(topics["genres"])
        combo = {
            "genre": g["name"],
            "hook": random.choice(g["hooks"]),
            "hero": random.choice(g["heroes"]),
            "conflict": random.choice(g["conflicts"]),
            "climax": random.choice(g["climaxes"]),
        }
    else:
        combo = random.choice(candidates)

prompt = f"""
Write a tight 40-scene Hindi moral drama for 2D puppet animation:
- Genre: {combo['genre']}
- Hook: {combo['hook']}
- Protagonist: {combo['hero']}
- Conflict: {combo['conflict']}
- Climax: {combo['climax']}

HARD RULES:
1. Scene 1 MUST open mid-argument spoken by Heroine, Elder, or Villain (NEVER Narrator).
2. At least 32 of the 40 scenes must be spoken by Heroine, Elder, or Villain (Narrator <= 8 short bridge lines).
3. Plant a concrete clue (bill, receipt, stamp, ledger line, phone message) in `planted_clue_scene` (scenes 2-12) and pay it off in Act 3/4.
4. Staging only: two-person standoffs, doorway entries, document arguments. NO chases, NO crowd fights, NO vehicle stunts.
5. `hindi_dialogue` must use Devanagari + punctuation only (no English words, no stage directions). Keep character/place spellings identical everywhere (e.g. बंगाल, never मंगाल).
6. Scene 40 ends with one easy trivia question matching `pinned_comment_hindi`.
7. Use spoken Hindustani, never stiff words (NO प्रविष्टि, आधिकारिक, सरकारी गेट पास at private venues).
8. Never re-discover an already-known clue ('मुझे याद आया'); each Act 2/3 scene must raise stakes or test the clue.
"""

MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
response = None
for model_name in MODELS:
    for attempt in range(5):
        try:
            print(f"Generating 40-scene dialogue script with {model_name} ({attempt + 1}/5)...")
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=StoryScript,
                    temperature=0.75,
                ),
            )
            if response and response.text:
                break
        except Exception as e:
            if "NOT_FOUND" in str(e) or "404" in str(e):
                print(f"  {model_name} unavailable, switching model...")
                break
            wait_sec = 4 * (attempt + 1)
            print(f"  {model_name} retry in {wait_sec}s: {e}")
            time.sleep(wait_sec)
    if response and response.text:
        break

if not response or not response.text:
    raise RuntimeError("All Gemini models failed.")

data = json.loads(response.text)
scenes = data.get("scenes", [])
spoken = sum(1 for s in scenes if s.get("speaker") != "Narrator")
if not scenes or scenes[0].get("speaker") == "Narrator":
    raise RuntimeError("Script gate failed: Scene 1 cannot be Narrator.")
if spoken < int(len(scenes) * 0.75):
    raise RuntimeError(f"Script gate failed: only {spoken}/{len(scenes)} spoken scenes.")
clue_num = int(data.get("planted_clue_scene", 0))
if not (2 <= clue_num <= 12):
    raise RuntimeError(f"Script gate failed: planted_clue_scene={clue_num} outside 2..12.")

os.makedirs("output", exist_ok=True)
with open("output/current_script.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"SUCCESS: {len(scenes)} scenes ({spoken} dialogue, clue @ scene {clue_num})")

hist_list = []
if os.path.exists("history.json"):
    with open("history.json", "r", encoding="utf-8") as hf:
        raw_hist = json.load(hf)
        hist_list = raw_hist if isinstance(raw_hist, list) else raw_hist.get("runs", [])
hist_list.append({"genre": combo["genre"], "hook": combo["hook"], "title": data["hindi_title"]})
with open("history.json", "w", encoding="utf-8") as hf:
    json.dump(hist_list[-30:], hf, ensure_ascii=False, indent=2)
