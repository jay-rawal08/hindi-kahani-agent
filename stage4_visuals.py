import json
import math
import os
import subprocess
import glob
import hashlib
from pathlib import Path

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

def render_scene_clip(page, words_path: str | None, clip_path: str, duration: float,
                      speaker: str, emotion: str, setting: str, action: str, scene_num: int,
                      left_preset: dict, right_preset: dict, active_side: str,
                      clue_text: str = "", bg_url: str = "") -> None:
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
    left_role = "Villain"
    right_role = "Heroine"
    bg_pool = get_bg_pool()
    title_str = manifest.get("hindi_title", "default")
    episode_seed = int(hashlib.md5(title_str.encode("utf-8")).hexdigest()[:8], 16)
    print(f"Loaded {len(bg_pool['all'])} painted backgrounds (episode seed: {episode_seed % 1000})")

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
            )

        browser.close()

    print(f"All {len(scenes)} puppet clips ready in output/clips/")

if __name__ == "__main__":
    main()
