import json
import os
import random

with open("topics.json", "r", encoding="utf-8") as f:
    genres = json.load(f)["genres"]

hist = []
if os.path.exists("history.json"):
    with open("history.json", "r", encoding="utf-8") as f:
        raw = json.load(f)
        if isinstance(raw, list):
            hist = raw
        elif isinstance(raw, dict):
            hist = raw.get("runs") or raw.get("used_combinations") or []

recent = {
    (h.get("genre"), h.get("hook"))
    for h in hist[-5:]
    if isinstance(h, dict)
}

candidates = [
    {
        "genre": g["name"],
        "hook": hook,
        "hero": random.choice(g["heroes"]),
        "conflict": random.choice(g["conflicts"]),
        "climax": random.choice(g["climaxes"]),
    }
    for g in genres
    for hook in g["hooks"]
    if (g["name"], hook) not in recent
]

if candidates:
    combo = random.choice(candidates)
else:
    g = genres[len(hist) % len(genres)]
    combo = {
        "genre": g["name"],
        "hook": random.choice(g["hooks"]),
        "hero": random.choice(g["heroes"]),
        "conflict": random.choice(g["conflicts"]),
        "climax": random.choice(g["climaxes"]),
    }

os.makedirs("output", exist_ok=True)
with open("output/current_topic.json", "w", encoding="utf-8") as f:
    json.dump(combo, f, ensure_ascii=False, indent=2)

print(f"Selected topic: {combo['genre']} | {combo['hook']}")
