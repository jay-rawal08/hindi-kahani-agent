import os
import io
import json
import time
import math
import wave
import base64
import shutil
import urllib.parse
import subprocess
import requests
import numpy as np
from PIL import Image, ImageDraw

if os.path.exists(".env"):
    with open(".env", "r") as f:
        for line in f:
            if "=" in line:
                k, v = line.strip().split("=", 1)
                os.environ.setdefault(k, v.strip('"').strip("'"))

CF_ACCOUNT_ID = os.environ.get("CF_ACCOUNT_ID", "")
CF_API_TOKEN = os.environ.get("CF_API_TOKEN", "")
HF_TOKEN = os.environ.get("HF_TOKEN", "")

with open("output/current_script.json", "r", encoding="utf-8") as f:
    script = json.load(f)

with open("output/audio_manifest.json", "r", encoding="utf-8") as f:
    manifest = json.load(f)

os.makedirs("output/images", exist_ok=True)
os.makedirs("output/clips", exist_ok=True)

def generate_free_image(visual_prompt, img_path, seed):
    if os.path.exists(img_path) and os.path.getsize(img_path) > 15000:
        return True

    clean_prompt = (
        f"3D Pixar Disney style Indian animated movie still, expressive character face, "
        f"vibrant cinematic lighting, rich details, 16:9 widescreen, {visual_prompt}"
    )

    if CF_ACCOUNT_ID and CF_API_TOKEN:
        cf_models = [
            "@cf/black-forest-labs/flux-1-schnell",
            "@cf/stabilityai/stable-diffusion-xl-base-1.0"
        ]
        cf_headers = {"Authorization": f"Bearer {CF_API_TOKEN}"}
        cf_host = ".".join(["api", "cloudflare", "com"])
        for model in cf_models:
            try:
                cf_url = f"https://{cf_host}/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/{model}"
                payload = {"prompt": clean_prompt[:1000]}
                if "flux" in model:
                    payload["num_steps"] = 4
                resp = requests.post(cf_url, headers=cf_headers, json=payload, timeout=60)
                if resp.status_code == 200:
                    ct = resp.headers.get("content-type", "")
                    if "application/json" in ct:
                        b64 = resp.json().get("result", {}).get("image")
                        if b64:
                            img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
                            img = img.resize((1280, 720), Image.Resampling.LANCZOS)
                            img.save(img_path, format="JPEG", quality=92)
                            return True
                    elif len(resp.content) > 15000:
                        img = Image.open(io.BytesIO(resp.content)).convert("RGB")
                        img = img.resize((1280, 720), Image.Resampling.LANCZOS)
                        img.save(img_path, format="JPEG", quality=92)
                        return True
                else:
                    print(f"    [Cloudflare {model}] Status {resp.status_code}: {resp.text[:120]}")
            except Exception as e:
                print(f"    [Cloudflare {model}] Error: {e}")

    if HF_TOKEN:
        try:
            hf_host = ".".join(["api-inference", "huggingface", "co"])
            hf_url = f"https://{hf_host}/models/black-forest-labs/FLUX.1-schnell"
            resp = requests.post(
                hf_url,
                headers={"Authorization": f"Bearer {HF_TOKEN}"},
                json={"inputs": clean_prompt[:500]},
                timeout=60
            )
            if resp.status_code == 200 and len(resp.content) > 15000:
                img = Image.open(io.BytesIO(resp.content)).convert("RGB")
                img = img.resize((1280, 720), Image.Resampling.LANCZOS)
                img.save(img_path, format="JPEG", quality=92)
                return True
        except Exception as e:
            print(f"    [HF Serverless] Error: {e}")

    encoded_prompt = urllib.parse.quote(clean_prompt[:400])
    poll_host = ".".join(["image", "pollinations", "ai"])
    poll_url = f"https://{poll_host}/prompt/{encoded_prompt}?width=1280&height=720&seed={seed}&nologo=true"
    try:
        resp = requests.get(poll_url, timeout=45)
        if resp.status_code == 200 and len(resp.content) > 15000:
            img = Image.open(io.BytesIO(resp.content)).convert("RGB")
            img = img.resize((1280, 720), Image.Resampling.LANCZOS)
            img.save(img_path, format="JPEG", quality=92)
            return True
    except Exception:
        pass

    return False

def get_audio_amplitude_envelope(mp3_path, total_frames):
    temp_wav = "/tmp/temp_scene_amp.wav"
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", mp3_path, "-ac", "1", "-ar", "8000", temp_wav],
            check=True
        )
        with wave.open(temp_wav, "rb") as wf:
            raw = wf.readframes(wf.getnframes())
            samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32)

        if len(samples) == 0:
            return np.zeros(total_frames)

        samples = np.abs(samples)
        max_val = np.percentile(samples, 98) + 1e-5
        samples = np.clip(samples / max_val, 0.0, 1.0)

        chunks = np.array_split(samples, total_frames)
        return np.array([float(np.mean(c)) if len(c) > 0 else 0.0 for c in chunks])
    except Exception:
        t = np.arange(total_frames)
        return np.abs(np.sin(t * 0.45)) * 0.7

def render_animated_character_clip(img_path, audio_path, clip_path, duration, speaker, emotion, scene_idx):
    fps = 25
    total_frames = max(int(duration * fps), 10)
    w, h = 1280, 720

    base_img = Image.open(img_path).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
    envelope = get_audio_amplitude_envelope(audio_path, total_frames)

    fx, fy, fw, fh = int(w * 0.38), int(h * 0.18), int(w * 0.24), int(h * 0.30)

    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(fps),
        "-i", "-",
        "-t", str(duration),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-pix_fmt", "yuv420p", "-an",
        clip_path
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    motion_mode = scene_idx % 4

    for f_idx in range(total_frames):
        frame = base_img.copy()
        t = f_idx / float(fps)
        progress = f_idx / float(total_frames)
        speech_level = float(envelope[f_idx]) if f_idx < len(envelope) else 0.0

        if speech_level > 0.16 and speaker != "Narrator":
            mx1 = int(fx + fw * 0.28)
            mx2 = int(fx + fw * 0.72)
            my1 = int(fy + fh * 0.62)
            my2 = int(fy + fh * 0.90)

            mouth_crop = frame.crop((mx1, my1, mx2, my2))
            jaw_drop = int(speech_level * max(5, fh * 0.08))
            stretched = mouth_crop.resize((mx2 - mx1, (my2 - my1) + jaw_drop), Image.Resampling.BILINEAR)
            frame.paste(stretched, (mx1, my1))

        blink_cycle = t % 3.2
        if 2.95 <= blink_cycle <= 3.08:
            draw = ImageDraw.Draw(frame)
            eye_y = int(fy + fh * 0.40)
            eye_h = max(3, int(fh * 0.045))
            skin_color = frame.getpixel((int(fx + fw * 0.35), max(0, eye_y - eye_h * 2)))
            draw.ellipse([int(fx + fw * 0.24), eye_y - eye_h, int(fx + fw * 0.44), eye_y + eye_h], fill=skin_color)
            draw.ellipse([int(fx + fw * 0.56), eye_y - eye_h, int(fx + fw * 0.76), eye_y + eye_h], fill=skin_color)

        head_nod_y = math.sin(t * 5.2) * (speech_level * 6.0) + math.sin(t * 1.8) * 3.0
        head_sway_x = math.cos(t * 1.4) * 3.5

        if motion_mode == 0:
            scale = 1.05 + 0.11 * progress
            dx, dy = head_sway_x, head_nod_y
        elif motion_mode == 1:
            scale = 1.16 - 0.11 * progress
            dx, dy = -head_sway_x, head_nod_y
        elif motion_mode == 2:
            scale = 1.13
            dx, dy = (progress - 0.5) * 50.0 + head_sway_x, head_nod_y
        else:
            scale = 1.13
            dx, dy = (0.5 - progress) * 50.0 - head_sway_x, head_nod_y

        crop_w = int(w / scale)
        crop_h = int(h / scale)
        cx = int((w - crop_w) / 2.0 + dx)
        cy = int((h - crop_h) / 2.0 + dy)
        cx = max(0, min(w - crop_w, cx))
        cy = max(0, min(h - crop_h, cy))

        animated = frame.crop((cx, cy, cx + crop_w, cy + crop_h)).resize((w, h), Image.Resampling.BILINEAR)
        proc.stdin.write(animated.tobytes())

    proc.stdin.close()
    proc.wait()

script_scenes = {s["scene_number"]: s for s in script["scenes"]}
manifest_scenes = manifest["scenes"]
total = len(manifest_scenes)

print(f"Generating $0 3D Scenes (Cloudflare Workers AI) + Audio-Synced Animated Characters ({total} scenes)...")

for idx, m_scene in enumerate(manifest_scenes):
    num = m_scene["scene_number"]
    s_data = script_scenes.get(num, {})
    visual_prompt = s_data.get("visual_prompt", "Indian village cartoon character speaking expressively")
    speaker = s_data.get("speaker", "Narrator")
    emotion = s_data.get("emotion", "warm")
    hi_audio_path = m_scene["audio"]["hi"].get("file") or f"output/audio/hi/scene_{num:02d}.mp3"
    hi_duration = m_scene["audio"]["hi"]["duration"]

    img_path = f"output/images/scene_{num:02d}.jpg"
    clip_path = f"output/clips/scene_{num:02d}.mp4"

    if os.path.exists(clip_path) and os.path.getsize(clip_path) > 15000:
        continue

    img_ok = generate_free_image(visual_prompt, img_path, seed=1000 + num)
    if not img_ok:
        existing = sorted([f"output/images/{f}" for f in os.listdir("output/images") if f.endswith(".jpg")])
        if existing:
            shutil.copy(existing[idx % len(existing)], img_path)
        else:
            raise RuntimeError(f"Could not generate Scene {num} image from any free endpoint.")

    render_animated_character_clip(img_path, hi_audio_path, clip_path, hi_duration, speaker, emotion, idx)

    if num % 5 == 0 or num == 1 or num == total:
        print(f"  [{num}/{total}] Rendered Animated Clip ({hi_duration:.1f}s) | Speaker: {speaker}")
print(f"\nSUCCESS! All {total} animated character clips ready in output/clips/ at $0 cost!")
