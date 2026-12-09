import os
import json
import random

with open("topics.json", "r", encoding="utf-8") as f:
    data = json.load(f)

with open("history.json", "r", encoding="utf-8") as f:
    history = json.load(f)

genres = data["genres"]
genre_index = len(history["used_combinations"]) % len(genres)
selected_genre = genres[genre_index]

while True:
    combo = {
        "genre": selected_genre["name"],
        "hook": random.choice(selected_genre["hooks"]),
        "hero": random.choice(selected_genre["heroes"]),
        "conflict": random.choice(selected_genre["conflicts"]),
        "climax": random.choice(selected_genre["climaxes"])
    }
    combo_key = f"{combo['genre']}|{combo['hook']}|{combo['hero']}|{combo['conflict']}|{combo['climax']}"
    if combo_key not in history["used_combinations"]:
        history["used_combinations"].append(combo_key)
        break

with open("history.json", "w", encoding="utf-8") as f:
    json.dump(history, f, indent=2)

os.makedirs("output", exist_ok=True)
with open("output/current_topic.json", "w", encoding="utf-8") as f:
    json.dump(combo, f, indent=2)

print(f"Selected Genre #{genre_index + 1}/7:\n", json.dumps(combo, indent=2))
