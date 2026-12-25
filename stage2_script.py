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
    speaker: Literal["Heroine", "Hero", "Elder", "Villain", "Friend", "Child", "Narrator"]
    emotion: Literal["warm", "sad", "angry", "laugh"]
    setting: Literal["room", "lane", "office", "market", "courtyard", "night"]
    action: Literal["talk", "walk", "laugh", "cry"]
    hindi_dialogue: str = Field(description="Natural spoken Hindi in Devanagari (14-22 words), zero Latin letters, zero digits (write numbers as Hindi words)")
    english_dialogue: str = Field(description="Short English subtitle translation")
    spanish_dialogue: str = Field(description="Short Spanish subtitle translation")

class StoryScript(BaseModel):
    hindi_title: str
    english_title: str
    thumbnail_hindi_text: str
    pinned_comment_hindi: str
    pinned_comment_english: str
    lead_type: Literal["Hero", "Heroine", "Both"] = Field(description="Primary protagonist type for casting")
    planted_clue_scene: int = Field(description="Scene number between 2 and 12 where a bill, receipt, stamp, or clue is planted")
    character_bible: str
    scenes: list[Scene] = Field(description="Exactly 56 scenes")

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
Write a gripping, broadcast-TV style 56-scene Hindi moral drama ('Dream Toon / Koo Koo TV' pacing) for 2D anime/cartoon character animation:
- Genre: {combo['genre']}
- Hook: {combo['hook']}
- Protagonist: {combo['hero']}
- Conflict: {combo['conflict']}
- Climax: {combo['climax']}

AVAILABLE ENSEMBLE ROLES (USE NATURALLY FOR RICH TV STORYTELLING):
- 'Hero' (honest young Indian man — son, vendor, student, tenant, or lawyer)
- 'Heroine' (honest young Indian woman — housewife, student, vendor, or working woman)
- 'Villain' (corrupt builder, arrogant landlady, greedy caterer, or unethical doctor)
- 'Elder' (wise grandfather/grandmother, honest police inspector, or senior doctor)
- 'Friend' (loyal best friend, helpful neighbor aunty, or honest security guard witness)
- 'Child' (innocent schoolboy/schoolgirl or poor village child when family/school emotion fits)
- 'Narrator' (brief scene-setting bridges only, <= 10 lines total)

EVENT-DRIVEN 4-LOCATION STRUCTURE (MANDATORY — NO CIRCULAR ARGUING):
- Act 1 Hook (Scenes 1-14, Location 1 e.g. 'room' or 'market'): Scene 1 MUST open mid-argument spoken by Hero, Heroine, Elder, or Villain (NEVER Narrator). Show the Villain secretly planting a trap or forging evidence in `planted_clue_scene` (scenes 2-12).
- Act 2 Struggle (Scenes 15-28, Location 2 e.g. 'lane' or 'market'): Move to a NEW setting! Protagonist and Friend/Child face public humiliation or false accusation. Every 3 scenes must introduce a new physical event.
- Act 3 Crisis (Scenes 29-42, Location 3 e.g. 'night' or 'office'): Move to a 3rd setting! Protagonist, Friend, and Elder/Inspector investigate, confront a witness, or uncover the hidden proof under time pressure.
- Act 4 Karma (Scenes 43-56, Location 4 e.g. 'courtyard' or 'office'): Move to a 4th setting! Public exposure of the Villain with concrete proof, emotional moral resolution, and Scene 56 ending with one easy trivia question matching `pinned_comment_hindi`.

HARD TECHNICAL RULES:
1. Exactly 56 scenes. At least 45 of the 56 scenes must be spoken by characters (Narrator <= 11 short lines).
2. Use all 6 settings naturally across the 4 acts: 'room', 'lane', 'office', 'market', 'courtyard', 'night'.
3. `hindi_dialogue` MUST use pure Devanagari + punctuation only: NO English/Latin letters, NO ₹ symbol, and NO digits (0-9). Always write numbers in Hindi words (e.g., write 'पचास हजार रुपये' instead of '₹50,000').
4. Never end dialogue with filler syllables like 'हम्म' or 'आह'. Keep character/place spellings identical everywhere (e.g. बंगाल, never मंगाल).
5. Use natural spoken Hindustani (NO stiff textbook Hindi like प्रविष्टि or आधिकारिक).
"""

MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
response = None
for model_name in MODELS:
    for attempt in range(5):
        try:
            print(f"Generating 56-scene 7-role script with {model_name} ({attempt + 1}/5)...")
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

roles_used = sorted({s.get("speaker") for s in scenes})
print(f"SUCCESS: {len(scenes)} scenes ({spoken} dialogue, clue @ scene {clue_num}, roles: {roles_used})")

hist_list = []
if os.path.exists("history.json"):
    with open("history.json", "r", encoding="utf-8") as hf:
        raw_hist = json.load(hf)
        hist_list = raw_hist if isinstance(raw_hist, list) else raw_hist.get("runs", [])
hist_list.append({"genre": combo["genre"], "hook": combo["hook"], "title": data["hindi_title"]})
with open("history.json", "w", encoding="utf-8") as hf:
    json.dump(hist_list[-50:], hf, ensure_ascii=False, indent=2)
