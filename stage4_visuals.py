import json
import math
import os
import subprocess
import glob
import hashlib
from pathlib import Path

def discover_character_library() -> dict[str, dict[str, dict[str, str]]]:
    lib = {r: {} for r in ["Heroine", "Hero", "Villain", "Elder", "Friend", "Child", "Narrator"]}
    if not os.path.isdir("assets/characters"):
        return lib
    for folder in sorted(os.listdir("assets/characters")):
        fdir = f"assets/characters/{folder}"
        if not os.path.isdir(fdir):
            continue
        poses = {}
        for pose in ["neutral", "talk", "angry", "sad"]:
            fp = f"{fdir}/{pose}.png"
            if os.path.exists(fp) and os.path.getsize(fp) > 2000:
                poses[pose] = Path(fp).resolve().as_uri()
        if not poses:
            continue
        matched_role = "Heroine"
        for role in ["Heroine", "Hero", "Villain", "Elder", "Friend", "Child", "Narrator"]:
            if folder.startswith(role):
                matched_role = role
                break
        lib[matched_role][folder] = poses
    return lib

def select_episode_ensemble(lib: dict, genre: str, episode_seed: int) -> dict[str, dict]:
    used_casts = set()
    if os.path.exists("history.json"):
        try:
            raw = json.load(open("history.json", "r", encoding="utf-8"))
            if isinstance(raw, list):
                used_casts = {item.get("cast_sig", "") for item in raw[-50:] if isinstance(item, dict)}
        except Exception:
            pass
    g = (genre or "").lower()
    affinities = []
    if any(k in g for k in ["clinic", "hospital", "doctor", "lab"]):
        affinities = ["doctor", "professional"]
    elif any(k in g for k in ["food", "dhaba", "momo", "tea", "vendor", "caterer", "wedding"]):
        affinities = ["vendor", "caterer", "saree"]
    elif any(k in g for k in ["coaching", "exam", "student", "school"]):
        affinities = ["student", "boy", "girl"]
    elif any(k in g for k in ["builder", "deposit", "broker", "rwa", "society"]):
        affinities = ["builder", "lady", "neighbor", "guard"]
    elif any(k in g for k in ["suspense", "police", "fraud", "scam", "justice"]):
        affinities = ["inspector", "lawyer", "guard"]
    chosen = {}
    for attempt in range(30):
        trial = {}
        sig_parts = []
        for idx, role in enumerate(["Heroine", "Hero", "Villain", "Elder", "Friend", "Child", "Narrator"]):
            variants = sorted(lib.get(role, {}).keys())
            if not variants:
                continue
            preferred = [v for v in variants if any(a in v.lower() for a in affinities)]
            pool = preferred if (preferred and attempt < 5) else variants
            pick = pool[(episode_seed + attempt * 11 + idx * 5) % len(pool)]
            hue_choices = [0, 0, 28, -28, 48, -48]
            hue_deg = hue_choices[(episode_seed // 7 + attempt + idx) % len(hue_choices)]
            trial[role] = {"name": pick, "poses": lib[role][pick], "hueDeg": hue_deg}
            sig_parts.append(f"{pick}:{hue_deg}")
        sig = "|".join(sig_parts)
        if sig not in used_casts or attempt == 29:
            chosen = trial
            try:
                if os.path.exists("history.json"):
                    hdata = json.load(open("history.json", "r", encoding="utf-8"))
                    if isinstance(hdata, list) and hdata:
                        hdata[-1]["cast_sig"] = sig
                        json.dump(hdata[-50:], open("history.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            except Exception:
                pass
            break
    if "Villain" not in chosen and "Elder" in chosen:
        chosen["Villain"] = chosen["Elder"]
    return chosen

def pick_ensemble_sprite(ensemble: dict, role: str, emotion: str, speaking: bool, mouth_shape: str) -> tuple[str, int]:
    entry = ensemble.get(role) or ensemble.get("Heroine") or ensemble.get("Hero")
    if not entry:
        return "", 0
    poses = entry["poses"]
    hue = entry.get("hueDeg", 0)
    if emotion == "angry" and "angry" in poses:
        url = poses["angry"] if (not speaking or mouth_shape != "closed") else poses.get("neutral", poses["angry"])
    elif emotion == "sad" and "sad" in poses:
        url = poses["sad"]
    elif speaking and mouth_shape != "closed" and "talk" in poses:
        url = poses["talk"]
    else:
        url = poses.get("neutral") or next(iter(poses.values()))
    return url, hue

def get_bg_pool() -> dict[str, list[str]]:
    all_bgs = sorted(glob.glob("assets/backgrounds/*.jpg"))
    pool = {"room": [], "lane": [], "office": [], "market": [], "courtyard": [], "night": [], "all": []}
    for f in all_bgs:
        uri = Path(f).resolve().as_uri()
        pool["all"].append(uri)
        name = os.path.basename(f).lower()
        for key in ["room", "lane", "office", "market", "courtyard", "night"]:
            if f"bg_{key}" in name:
                pool[key].append(uri)
    return pool

def pick_painted_bg(pool: dict[str, list[str]], setting: str, episode_seed: int, scene_num: int) -> str:
    if not pool["all"]:
        return ""
    s = (setting or "room").lower()
    cat = "room"
    if any(k in s for k in ["night", "dark", "storm", "haveli"]):
        cat = "night"
    elif any(k in s for k in ["market", "dhaba", "stall", "food", "shop", "wedding"]):
        cat = "market"
    elif any(k in s for k in ["courtyard", "garden", "terrace", "village", "temple", "ghat", "farm"]):
        cat = "courtyard"
    elif any(k in s for k in ["office", "clinic", "court", "police", "bank", "class", "school"]):
        cat = "office"
    elif any(k in s for k in ["lane", "street", "road", "park", "station"]):
        cat = "lane"
    choices = pool.get(cat) or pool["all"]
    idx = (episode_seed + scene_num * 3) % len(choices)
    return choices[idx]
from playwright.sync_api import sync_playwright

FPS = 25

CAST_POOL = {
    "Heroine": [
        {"tunic": "#e07a5f", "skin": "#f4c29f", "hair": "#1b1716", "pants": "#2b2d42", "mustache": False, "bindi": True,  "pallu": True,  "glasses": False, "cap": False, "apron": False},
        {"tunic": "#2a9d8f", "skin": "#e8b48a", "hair": "#1f1a18", "pants": "#1d3557", "mustache": False, "bindi": True,  "pallu": False, "glasses": False, "cap": False, "apron": False},
        {"tunic": "#e9c46a", "skin": "#f6c9a8", "hair": "#231916", "pants": "#3d405b", "mustache": False, "bindi": False, "pallu": False, "glasses": True,  "cap": False, "apron": False},
        {"tunic": "#9b5de5", "skin": "#d99b72", "hair": "#1a1615", "pants": "#22223b", "mustache": False, "bindi": True,  "pallu": True,  "glasses": False, "cap": False, "apron": False},
        {"tunic": "#f4a261", "skin": "#f1be96", "hair": "#261c19", "pants": "#264653", "mustache": False, "bindi": True,  "pallu": False, "glasses": False, "cap": False, "apron": True},
        {"tunic": "#0096c7", "skin": "#e5af84", "hair": "#1c1817", "pants": "#1b263b", "mustache": False, "bindi": False, "pallu": False, "glasses": False, "cap": False, "apron": False},
    ],
    "Elder": [
        {"tunic": "#6d597a", "skin": "#e2ac84", "hair": "#d8dee9", "pants": "#353535", "mustache": True,  "bindi": False, "pallu": False, "glasses": True,  "cap": False, "apron": False},
        {"tunic": "#8d99ae", "skin": "#d59a70", "hair": "#e5e9f0", "pants": "#2b2d42", "mustache": False, "bindi": True,  "pallu": True,  "glasses": True,  "cap": False, "apron": False},
        {"tunic": "#b5838d", "skin": "#eab892", "hair": "#cbd5e1", "pants": "#3d405b", "mustache": True,  "bindi": False, "pallu": False, "glasses": False, "cap": True,  "apron": False},
        {"tunic": "#588157", "skin": "#cf9368", "hair": "#f1f5f9", "pants": "#283618", "mustache": True,  "bindi": False, "pallu": False, "glasses": True,  "cap": False, "apron": False},
    ],
    "Villain": [
        {"tunic": "#9e2a2b", "skin": "#d89a6c", "hair": "#181514", "pants": "#1d1e2c", "mustache": True,  "bindi": False, "pallu": False, "glasses": False, "cap": False, "apron": False},
        {"tunic": "#3d405b", "skin": "#c98a5b", "hair": "#2b2624", "pants": "#141414", "mustache": True,  "bindi": False, "pallu": False, "glasses": True,  "cap": False, "apron": False},
        {"tunic": "#7f4f24", "skin": "#e0a578", "hair": "#1f1a18", "pants": "#2b2d42", "mustache": True,  "bindi": False, "pallu": False, "glasses": False, "cap": True,  "apron": False},
        {"tunic": "#6a040f", "skin": "#d29264", "hair": "#191514", "pants": "#22223b", "mustache": False, "bindi": True,  "pallu": True,  "glasses": False, "cap": False, "apron": False},
        {"tunic": "#4a4e69", "skin": "#c48456", "hair": "#2e2927", "pants": "#1b1b1e", "mustache": True,  "bindi": False, "pallu": False, "glasses": False, "cap": False, "apron": True},
    ],
    "Narrator": [
        {"tunic": "#457b9d", "skin": "#eab892", "hair": "#1f1a18", "pants": "#2b2d42", "mustache": False, "bindi": False, "pallu": False, "glasses": True,  "cap": False, "apron": False},
    ],
}

def cast_episode_roles(episode_seed: int) -> dict[str, dict]:
    cast = {}
    for idx, (role, options) in enumerate(CAST_POOL.items()):
        cast[role] = options[(episode_seed + idx * 7) % len(options)]
    cast["Hero"] = cast["Villain"]
    cast["Friend"] = cast["Heroine"]
    cast["Child"] = cast["Heroine"]
    cast["Hero"] = cast["Villain"]
    cast["Friend"] = cast["Heroine"]
    cast["Child"] = cast["Heroine"]
    return cast

ROLE_PRESETS = cast_episode_roles(0)
ROLE_PRESETS["Hero"] = ROLE_PRESETS["Villain"]
ROLE_PRESETS["Friend"] = ROLE_PRESETS["Heroine"]
ROLE_PRESETS["Child"] = ROLE_PRESETS["Heroine"]
ROLE_PRESETS["Hero"] = ROLE_PRESETS["Villain"]
ROLE_PRESETS["Friend"] = ROLE_PRESETS["Heroine"]
ROLE_PRESETS["Child"] = ROLE_PRESETS["Heroine"]
ROLE_PRESETS["Hero"] = ROLE_PRESETS["Villain"]
ROLE_PRESETS["Friend"] = ROLE_PRESETS["Heroine"]
ROLE_PRESETS["Child"] = ROLE_PRESETS["Heroine"]

def get_bg_pool() -> dict[str, list[str]]:
    all_bgs = sorted(glob.glob("assets/backgrounds/*.jpg"))
    pool = {"room": [], "lane": [], "office": [], "market": [], "courtyard": [], "night": [], "all": []}
    for f in all_bgs:
        uri = Path(f).resolve().as_uri()
        pool["all"].append(uri)
        name = os.path.basename(f).lower()
        for key in ["room", "lane", "office", "market", "courtyard", "night"]:
            if f"bg_{key}" in name:
                pool[key].append(uri)
    return pool

def pick_painted_bg(pool: dict[str, list[str]], setting: str, episode_seed: int, scene_num: int) -> str:
    if not pool["all"]:
        return ""
    s = (setting or "room").lower()
    cat = "room"
    if any(k in s for k in ["night", "dark", "storm", "haveli"]):
        cat = "night"
    elif any(k in s for k in ["market", "dhaba", "stall", "food", "shop", "wedding"]):
        cat = "market"
    elif any(k in s for k in ["courtyard", "garden", "terrace", "village", "temple", "ghat", "farm"]):
        cat = "courtyard"
    elif any(k in s for k in ["office", "clinic", "court", "police", "bank", "class", "school"]):
        cat = "office"
    elif any(k in s for k in ["lane", "street", "road", "park", "station"]):
        cat = "lane"
    choices = pool.get(cat) or pool["all"]
    idx = (episode_seed + scene_num * 3) % len(choices)
    return choices[idx]
from playwright.sync_api import sync_playwright

FPS = 25

ROLE_PRESETS = {
    "Villain":  {"tunic": "url(#kurtaG)", "mustache": True,  "bindi": False, "pallu": False, "glasses": False, "cap": False, "apron": False},
    "Heroine":  {"tunic": "#2a7b88",      "mustache": False, "bindi": True,  "pallu": True,  "glasses": False, "cap": False, "apron": False},
    "Elder":    {"tunic": "#5c6b73",      "mustache": True,  "bindi": False, "pallu": False, "glasses": True,  "cap": False, "apron": False},
    "Narrator": {"tunic": "#8c6d46",      "mustache": True,  "bindi": False, "pallu": False, "glasses": False, "cap": True,  "apron": False},
}

def short_clue(text: str, limit: int = 34) -> str:
    words = (text or "").split()
    out = ""
    for w in words:
        cand = f"{out} {w}".strip()
        if len(cand) > limit:
            break
        out = cand
    return (out + "…") if out and len(out) < len((text or "").strip()) else (out or (text or "")[:limit])

def word_visemes(word: str) -> list[str]:
    out = []
    for ch in word:
        if ch in "ओऔऊुूोौ":
            out.append("round")
        elif ch in "इईएऐिीेै":
            out.append("wide")
        elif ch in "अआा":
            out.append("open")
        elif ch in "पफबभम":
            out.append("closed")
    return out or ["open", "wide"]

def build_viseme_timeline(words_path: str | None) -> list[tuple[float, float, str]]:
    if not words_path or not os.path.exists(words_path):
        return []
    with open(words_path, "r", encoding="utf-8") as f:
        words = json.load(f)
    spans = []
    for w in words:
        s, e = float(w["start"]), float(w["end"])
        seq = word_visemes(w.get("text", ""))
        step = max(0.05, (e - s) / len(seq))
        for i, v in enumerate(seq):
            spans.append((s + i * step, min(e, s + (i + 1) * step), v))
    return spans

def viseme_at(spans: list[tuple[float, float, str]], t: float) -> tuple[str, bool]:
    for s, e, v in spans:
        if s <= t <= e:
            return v, v != "closed"
    return "closed", False

def map_emotion(raw: str) -> str:
    text = (raw or "").lower()
    if any(k in text for k in ("angr", "guss", "shout", "tense", "argue")):
        return "angry"
    if any(k in text for k in ("sad", "cry", "worr", "fear")):
        return "sad"
    if any(k in text for k in ("laugh", "happy", "joy")):
        return "laugh"
    return "warm"

ROLE_PRESETS["Hero"] = ROLE_PRESETS["Villain"]
ROLE_PRESETS["Friend"] = ROLE_PRESETS["Heroine"]
ROLE_PRESETS["Child"] = ROLE_PRESETS["Heroine"]

def render_scene_clip(page, words_path: str | None, clip_path: str, duration: float,
                      speaker: str, emotion: str, setting: str, action: str, scene_num: int,
                      left_preset: dict, right_preset: dict, active_side: str,
                      clue_text: str = "", bg_url: str = "", left_role: str = "Villain", right_role: str = "Heroine", ensemble: dict | None = None) -> None:
    total_frames = max(int(round(duration * FPS)), 10)
    spans = build_viseme_timeline(words_path)
    is_narrator = speaker == "Narrator"

    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", "png", "-r", str(FPS), "-i", "-",
        "-t", str(duration), "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "22", "-pix_fmt", "yuv420p", clip_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    for f_idx in range(total_frames):
        t = f_idx / float(FPS)
        walk_in = scene_num == 1 and t < 1.2
        if walk_in:
            shot = "wide"
        elif (not is_narrator) and emotion in ("angry", "sad") and (f_idx / float(total_frames)) > 0.45:
            shot = "closeupA" if active_side == "A" else "closeupB"
        else:
            shot = "medium"
        ax = 340 + min(t, 1.2) * 145 if scene_num == 1 else 485

        if spans:
            viseme, active_mouth = viseme_at(spans, t)
        else:
            viseme = ["open", "wide", "round", "closed"][int(t * 7) % 4]
            active_mouth = viseme != "closed"

        speaking = (not is_narrator) and active_mouth
        a_talks = speaking and active_side == "A"
        b_talks = speaking and active_side == "B"
        talk_lvl = 0.85 if speaking else 0.0

        def state_for(side: str, talks: bool) -> str:
            if side == "A" and walk_in:
                return "walk"
            if side == active_side and action == "laugh":
                return "laugh"
            return "talk" if talks else "idle"

        actor_a = {
            **left_preset,
            "x": ax, "facing": 1,
            "state": state_for("A", a_talks),
            "emotion": emotion if active_side == "A" else "warm",
            "t": t, "talk": talk_lvl if a_talks else 0.0,
            "viseme": viseme if a_talks else "closed",
            "hand": "point" if (a_talks and math.sin(t * 2.2) > 0.35) else "open",
        }
        actor_b = {
            **right_preset,
            "x": 795, "facing": -1,
            "state": state_for("B", b_talks),
            "emotion": emotion if active_side == "B" else "warm",
            "t": t, "talk": talk_lvl if b_talks else 0.0,
            "viseme": viseme if b_talks else "closed",
            "hand": "point" if (b_talks and math.sin(t * 2.2) > 0.35) else "open",
        }

        if ensemble:
            url_a, hue_a = pick_ensemble_sprite(ensemble, left_role, actor_a.get("emotion", "warm"), bool(actor_a.get("speak") or actor_a.get("speaking")), actor_a.get("viseme") or actor_a.get("mouth", "closed"))
            url_b, hue_b = pick_ensemble_sprite(ensemble, right_role, actor_b.get("emotion", "warm"), bool(actor_b.get("speak") or actor_b.get("speaking")), actor_b.get("viseme") or actor_b.get("mouth", "closed"))
            actor_a["spriteUrl"] = url_a
            actor_a["hueDeg"] = hue_a
            actor_b["spriteUrl"] = url_b
            actor_b["hueDeg"] = hue_b
        page.evaluate("(scene) => window.setScene(scene)", {
            "shot": "wide" if (clue_text and 0.6 <= t <= 2.4) else shot,
            "setting": setting,
            "bgUrl": bg_url,
            "clueText": clue_text if (0.6 <= t <= 2.4) else "",
            "actorA": actor_a, "actorB": actor_b,
        })
        proc.stdin.write(page.screenshot(type="png"))

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed on scene {scene_num:02d} (exit {rc})")

def main() -> None:
    with open("output/audio_manifest.json", "r", encoding="utf-8") as f:
        manifest = json.load(f)

    os.makedirs("output/clips", exist_ok=True)
    with open("output/current_script.json", "r", encoding="utf-8") as sf:
        clue_scene = int(json.load(sf).get("planted_clue_scene", 0))
    scenes = manifest.get("scenes", [])
    bg_pool = get_bg_pool()
    char_lib = discover_character_library()
    genre_str = manifest.get("genre", "")
    if os.path.exists("output/current_topic.json"):
        try:
            genre_str = json.load(open("output/current_topic.json", "r", encoding="utf-8")).get("genre", genre_str)
        except Exception:
            pass
    title_str = manifest.get("hindi_title", "default")
    episode_seed = int(hashlib.md5(title_str.encode("utf-8")).hexdigest()[:8], 16)
    global ROLE_PRESETS
    ROLE_PRESETS = cast_episode_roles(episode_seed)
    ROLE_PRESETS["Hero"] = ROLE_PRESETS["Villain"]
    ROLE_PRESETS["Friend"] = ROLE_PRESETS["Heroine"]
    ROLE_PRESETS["Child"] = ROLE_PRESETS["Heroine"]
    ROLE_PRESETS["Hero"] = ROLE_PRESETS["Villain"]
    ROLE_PRESETS["Friend"] = ROLE_PRESETS["Heroine"]
    ROLE_PRESETS["Child"] = ROLE_PRESETS["Heroine"]
    ROLE_PRESETS["Hero"] = ROLE_PRESETS["Villain"]
    ROLE_PRESETS["Friend"] = ROLE_PRESETS["Heroine"]
    ROLE_PRESETS["Child"] = ROLE_PRESETS["Heroine"]
    ensemble = select_episode_ensemble(char_lib, genre_str, episode_seed)
    protagonist_role = "Hero" if any(s.get("speaker") == "Hero" for s in scenes) else "Heroine"
    left_role = "Villain"
    right_role = protagonist_role
    print("Cast selected:", {k: v["name"] for k, v in ensemble.items()})
    print(f"Loaded {len(bg_pool['all'])} painted backgrounds & cast distinct characters (seed: {episode_seed % 1000})")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.goto(Path("puppet_stage.html").resolve().as_uri())

        for m_scene in scenes:
            num = m_scene["scene_number"]
            speaker = m_scene.get("speaker", "Heroine")
            emotion = map_emotion(m_scene.get("emotion", "warm"))
            setting = m_scene.get("setting", "room")
            action = m_scene.get("action", "talk")
            hi_info = m_scene["audio"]["hi"]
            clip_path = f"output/clips/scene_{num:02d}.mp4"

            if os.path.exists(clip_path) and os.path.getsize(clip_path) > 25000:
                continue

            if speaker == "Heroine":
                right_role = "Heroine"
                active_side = "B"
            elif speaker in ("Villain", "Elder"):
                left_role = speaker
                active_side = "A"
            else:
                active_side = "A"

            bg_url = pick_painted_bg(bg_pool, setting, episode_seed, num)
            render_scene_clip(
                page, hi_info.get("words"), clip_path, float(hi_info["duration"]),
                speaker, emotion, setting, action, num,
                ROLE_PRESETS[left_role], ROLE_PRESETS[right_role], active_side,
                clue_text=(short_clue(m_scene.get("hindi_dialogue", "")) if num == clue_scene else ""),
                bg_url=bg_url,
                left_role=left_role,
                right_role=right_role,
                ensemble=ensemble,
                )

        browser.close()

    print(f"All {len(scenes)} puppet clips ready in output/clips/")

if __name__ == "__main__":
    main()
