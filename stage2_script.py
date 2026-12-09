import os
import json
import time
import random
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

if os.path.exists(".env"):
    with open(".env", "r") as f:
        for line in f:
            if line.startswith("GEMINI_API_KEY="):
                os.environ["GEMINI_API_KEY"] = line.strip().split("=", 1)[1].strip('"')

client = genai.Client()

class Scene(BaseModel):
    scene_number: int
    act: str = Field(description="Act 1 Hook, Act 2 Struggle, Act 3 Crisis, or Act 4 Karma")
    speaker: str = Field(description="Narrator, Heroine, Elder, or Villain")
    emotion: str = Field(description="warm, sad, angry, dramatic, or happy")
    visual_prompt: str = Field(description="Detailed 16:9 3D Pixar-style cartoon starting frame description including exact character appearance and camera angle")
    motion_prompt: str = Field(description="Short 10-15 word animation action prompt describing character movement, facial expression, mouth talking, and gestures")
    hindi_dialogue: str = Field(description="Expressive, natural Hindi dialogue or narration (16-22 words per scene)")
    english_dialogue: str = Field(description="Natural English translation")
    spanish_dialogue: str = Field(description="Natural Spanish translation")

class StoryScript(BaseModel):
    hindi_title: str = Field(description="Catchy Hindi Kahani YouTube/Facebook title")
    english_title: str = Field(description="Catchy English translation of title")
    thumbnail_hindi_text: str = Field(description="3-4 bold Hindi words for thumbnail")
    pinned_comment_hindi: str = Field(description="Specific story-based trivia question in Hindi to trigger comments")
    pinned_comment_english: str = Field(description="Same trivia question in English")
    character_bible: str = Field(description="Fixed visual appearance of all 3-4 main characters so images stay consistent")
    scenes: list[Scene] = Field(description="Exactly 60 scenes totaling 950-1150 Hindi words for an 8-10 minute viral video")

if os.path.exists("output/current_topic.json"):
    with open("output/current_topic.json", "r", encoding="utf-8") as f:
        combo = json.load(f)
else:
    with open("topics.json", "r", encoding="utf-8") as f:
        topics = json.load(f)
    g = random.choice(topics["genres"])
    combo = {
        "genre": g["name"],
        "hook": random.choice(g["hooks"]),
        "hero": random.choice(g["heroes"]),
        "conflict": random.choice(g["conflicts"]),
        "climax": random.choice(g["climaxes"])
    }

prompt = f"""
Write a deeply emotional, high-retention 8-to-10-minute Indian moral cartoon story ('Hindi Kahani') based on this exact viral blueprint:
- Story Genre & Style: {combo['genre']}
- Opening Hook & Setting: {combo['hook']}
- Protagonist: {combo['hero']}
- Conflict/Villain: {combo['conflict']}
- Climax Twist: {combo['climax']}

CRITICAL REQUIREMENTS FOR VIRAL RETENTION (MILLIONS OF VIEWS):
1. Adapt the storytelling tone, pacing, and atmosphere strictly to the 'Story Genre & Style' above (e.g., glowing fantasy effects if Magical, eerie shadows if Supernatural, fast detective clues if Suspense, mouth-watering food if Street Food).
2. Generate EXACTLY 60 scenes (each ~16-22 words of Hindi dialogue/narration) so the total video runs 8 to 10 minutes with fast scene cuts and layered suspense.
3. Define a strict 'character_bible' (exact clothing colors, age, hairstyle, 3D stylized cartoon look) and repeat the relevant character's exact visual description inside EVERY 'visual_prompt'.
4. For every scene, write a clear 'motion_prompt' focused strictly on character animation (e.g., "3D Indian cartoon character speaking expressively with lip movement, blinking eyes, gesturing hands, cinematic lighting, smooth animation").
5. DO NOT break the fourth wall or ask viewers to "like and subscribe" in the middle of the story—keep the suspense and emotional immersion 100% uninterrupted from Scene 1 to Scene 59.
6. In the final scene (Scene 60), after the moral lesson, have the Narrator ask a direct, easy-to-answer trivia question about a specific detail from the story to spark comments (matching 'pinned_comment_hindi').
7. Provide accurate, emotionally resonant Hindi, English, and Spanish dialogue for every single scene.
"""

MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]
response = None

for model_name in MODELS:
    for attempt in range(6):
        try:
            print(f"Generating 60-scene [{combo['genre'].split('(')[0].strip()}] script with {model_name} (attempt {attempt + 1}/6)...")
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=StoryScript,
                    temperature=0.8,
                ),
            )
            if response and response.text:
                break
        except Exception as e:
            wait_sec = 5 * (attempt + 1)
            print(f"Model {model_name} busy/unavailable ({e}). Waiting {wait_sec}s before retry...")
            time.sleep(wait_sec)
    if response and response.text:
        break

if not response or not response.text:
    raise RuntimeError("All Gemini models failed after retries.")

os.makedirs("output", exist_ok=True)
with open("output/current_script.json", "w", encoding="utf-8") as f:
    f.write(response.text)

data = json.loads(response.text)
print(f"\nSUCCESS! Genre: {combo['genre']}")
print(f"Generated Title: {data['hindi_title']} | {data['english_title']}")
print(f"Total Scenes Generated: {len(data['scenes'])}")
