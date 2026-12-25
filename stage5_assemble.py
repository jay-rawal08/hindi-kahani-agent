import os
import glob
import json
import subprocess
from PIL import Image, ImageDraw, ImageFont

with open("output/audio_manifest.json", "r", encoding="utf-8") as f:
    manifest = json.load(f)

script_data = {}
if os.path.exists("output/current_script.json"):
    with open("output/current_script.json", "r", encoding="utf-8") as f:
        script_data = json.load(f)

scenes = manifest["scenes"]
print(f"Assembling {len(scenes)} scenes with broadcast soundscape & location transitions...")

os.makedirs("output/segments", exist_ok=True)
os.makedirs("output/sfx_gen", exist_ok=True)
concat_list_hi = []
en_audio_list = []
es_audio_list = []

def format_srt_time(seconds):
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"

def ensure_sfx_library():
    """Uses custom MP3s in assets/sfx/ if present; otherwise synthesizes crisp $0 FFmpeg SFX."""
    sfx_map = {}
    specs = {
        "sting": ("sine=frequency=110:duration=1.1,afade=t=in:ss=0:d=0.05,afade=t=out:st=0.4:d=0.7,volume=0.45", "assets/sfx/sting.mp3"),
        "knock": ("anoisesrc=d=0.45:c=pink:r=44100,lowpass=f=450,afade=t=out:st=0.1:d=0.35,volume=0.55", "assets/sfx/knock.mp3"),
        "paper": ("anoisesrc=d=0.6:c=white:r=44100,bandpass=f=2400:w=1200,afade=t=in:ss=0:d=0.1,afade=t=out:st=0.3:d=0.3,volume=0.25", "assets/sfx/paper.mp3"),
        "stamp": ("sine=frequency=85:duration=0.35,afade=t=out:st=0.05:d=0.3,volume=0.6", "assets/sfx/stamp.mp3"),
    }
    for key, (lavfi, custom_path) in specs.items():
        if os.path.exists(custom_path) and os.path.getsize(custom_path) > 2000:
            sfx_map[key] = custom_path
        else:
            gen_path = f"output/sfx_gen/{key}.m4a"
            if not os.path.exists(gen_path):
                subprocess.run([
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-f", "lavfi", "-i", lavfi,
                    "-c:a", "aac", "-b:a", "96k", gen_path
                ], check=True)
            sfx_map[key] = gen_path
    return sfx_map

sfx_lib = ensure_sfx_library()
clue_scene_num = int(script_data.get("planted_clue_scene", 0))

srt_lines = []
current_time = 0.0
prev_setting = None

for idx, scene in enumerate(scenes):
    num = scene["scene_number"]
    clip_path = f"output/clips/scene_{num:02d}.mp4"
    hi_audio = scene["audio"]["hi"]["file"]
    hi_dur = float(scene["audio"]["hi"]["duration"])
    seg_path = f"output/segments/seg_{num:02d}.mp4"

    emotion = (scene.get("emotion") or "").lower()
    action = (scene.get("action") or "").lower()
    act = (scene.get("act") or "").lower()
    setting = (scene.get("setting") or "room").lower()

    # Smooth 0.25s fade-in when entering a NEW location (broadcast TV transition)
    location_changed = (prev_setting is not None and setting != prev_setting) or (idx == 0)
    prev_setting = setting

    chosen_sfx = None
    if num == clue_scene_num or "stamp" in action or "receipt" in action:
        chosen_sfx = sfx_lib.get("stamp")
    elif "paper" in action or "file" in action or "document" in action:
        chosen_sfx = sfx_lib.get("paper")
    elif "knock" in action or "door" in action or num == 1:
        chosen_sfx = sfx_lib.get("knock")
    elif "crisis" in act or emotion == "angry":
        chosen_sfx = sfx_lib.get("sting")

    if location_changed:
        vf_chain = "fade=t=in:st=0:d=0.25"
        v_args = ["-vf", vf_chain, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p"]
    else:
        v_args = ["-c:v", "copy"]

    if chosen_sfx and os.path.exists(chosen_sfx):
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", clip_path, "-i", hi_audio, "-i", chosen_sfx,
            "-filter_complex", "[1:a]volume=1.0[v];[2:a]volume=0.35[s];[v][s]amix=inputs=2:duration=first:dropout_transition=1[aout]",
            "-map", "0:v", "-map", "[aout]",
            *v_args,
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", seg_path
        ]
    else:
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", clip_path, "-i", hi_audio,
            "-map", "0:v", "-map", "1:a",
            *v_args,
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", seg_path
        ]
    subprocess.run(cmd, check=True)
    concat_list_hi.append(f"file '{os.path.abspath(seg_path)}'")

    start_ts = format_srt_time(current_time)
    end_ts = format_srt_time(current_time + hi_dur)
    srt_lines.append(f"{num}\n{start_ts} --> {end_ts}\n{scene['hindi_dialogue']}\n")
    current_time += hi_dur

    if 'en' in scene['audio']:
        en_audio_list.append(f"file '{os.path.abspath(scene['audio']['en']['file'])}'")
    if 'es' in scene['audio']:
        es_audio_list.append(f"file '{os.path.abspath(scene['audio']['es']['file'])}'")

with open("output/concat_hi.txt", "w") as f:
    f.write("\n".join(concat_list_hi))

with open("output/subtitles_hi.srt", "w", encoding="utf-8") as f:
    f.write("\n".join(srt_lines))

# 2. Concatenate Raw Voice Master & Mix Auto-Ducking BGM + Subtle Room Ambience
raw_yt_master = "output/raw_youtube_hi.mp4"
yt_master = "output/final_youtube_hi.mp4"

subprocess.run([
    "ffmpeg", "-y", "-loglevel", "error",
    "-f", "concat", "-safe", "0", "-i", "output/concat_hi.txt",
    "-c", "copy", raw_yt_master
], check=True)

music_files = sorted(glob.glob("assets/music/*.mp3") + glob.glob("assets/music/*.wav"))
bgm_path = "output/ambient_bgm.m4a"
ambience_path = "output/room_ambience.m4a"

if music_files:
    bgm_source = music_files[0]
else:
    # Warm Indian tanpura-inspired harmonic drone (Sa-Pa-Sa)
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", "sine=frequency=130.81:sample_rate=44100",
        "-f", "lavfi", "-i", "sine=frequency=196.00:sample_rate=44100",
        "-f", "lavfi", "-i", "sine=frequency=261.63:sample_rate=44100",
        "-filter_complex", "[0:a][1:a][2:a]amix=inputs=3:duration=first,lowpass=f=320,volume=0.32[out]",
        "-map", "[out]", "-t", str(int(current_time) + 5),
        "-c:a", "aac", "-b:a", "128k", bgm_path
    ], check=True)
    bgm_source = bgm_path

# Soft natural room/breeze ambience bed so pauses feel organic
subprocess.run([
    "ffmpeg", "-y", "-loglevel", "error",
    "-f", "lavfi", "-i", f"anoisesrc=d={int(current_time) + 5}:c=pink:r=44100",
    "-af", "lowpass=f=280,highpass=f=60,volume=0.04",
    "-c:a", "aac", "-b:a", "96k", ambience_path
], check=True)

# Mix Voice (100%) + Sidechain-Ducked BGM (22% -> 7%) + Subtle Room Ambience
subprocess.run([
    "ffmpeg", "-y", "-loglevel", "error",
    "-i", raw_yt_master,
    "-stream_loop", "-1", "-i", bgm_source,
    "-i", ambience_path,
    "-filter_complex",
    "[0:a]asplit=2[voice][sc];[1:a]volume=0.22[bgm];[bgm][sc]sidechaincompress=threshold=0.03:ratio=6:attack=40:release=350[ducked];[voice][ducked][2:a]amix=inputs=3:duration=first:dropout_transition=2[aout]",
    "-map", "0:v", "-map", "[aout]",
    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
    "-shortest", yt_master
], check=True)
print(f"Created YouTube 16:9 Master with Broadcast Soundscape: {yt_master}")

# 3. Create 9:16 Viral YouTube Short Cliffhanger (1080x1920)
yt_short = "output/final_youtube_short.mp4"
mid_start = max(1, len(scenes) // 2 - 2)
short_concat_lines = [concat_list_hi[i] for i in range(mid_start, min(mid_start + 4, len(concat_list_hi)))]
with open("output/concat_short.txt", "w") as f:
    f.write("\n".join(short_concat_lines))

subprocess.run([
    "ffmpeg", "-y", "-loglevel", "error",
    "-f", "concat", "-safe", "0", "-i", "output/concat_short.txt",
    "-c", "copy", "output/raw_short.mp4"
], check=True)

subprocess.run([
    "ffmpeg", "-y", "-loglevel", "error",
    "-i", "output/raw_short.mp4",
    "-t", "55",
    "-vf", "split[bg][fg];[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:8[bg_blur];[fg]scale=1080:-2[fg_scaled];[bg_blur][fg_scaled]overlay=(W-w)/2:(H-h)/2",
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
    "-c:a", "aac", "-b:a", "192k", yt_short
], check=True)
print(f"Created 9:16 Viral YouTube Short Cliffhanger: {yt_short}")

# 4. Generate High-CTR Split-Screen Thumbnail with Cinematic Rim Vignette
thumb_path = "output/thumbnail.jpg"
frame_left_path = "/tmp/thumb_left.jpg"
frame_right_path = "/tmp/thumb_right.jpg"

left_clip = "output/clips/scene_01.mp4"
mid_idx = max(2, int(len(scenes) * 0.55))
right_clip = f"output/clips/scene_{mid_idx:02d}.mp4" if os.path.exists(f"output/clips/scene_{mid_idx:02d}.mp4") else left_clip

subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.4", "-i", left_clip, "-vframes", "1", frame_left_path], check=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.4", "-i", right_clip, "-vframes", "1", frame_right_path], check=True)

img_left = Image.open(frame_left_path).resize((640, 720))
img_right = Image.open(frame_right_path).resize((640, 720))

canvas = Image.new("RGB", (1280, 720))
canvas.paste(img_left, (0, 0))
canvas.paste(img_right, (640, 0))

draw = ImageDraw.Draw(canvas)
draw.rectangle([0, 0, 1279, 719], outline="#FFD700", width=16)
draw.line([(640, 0), (640, 720)], fill="#FFFFFF", width=10)

draw.rectangle([40, 560, 1240, 685], fill="#D90429", outline="#FFD700", width=6)
font_path = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"
font = ImageFont.truetype(font_path, 58) if os.path.exists(font_path) else ImageFont.load_default()
hook_text = script_data.get("thumbnail_hindi_text") or manifest.get("thumbnail_hindi_text", "अनोखी हिंदी कहानी")
draw.text((640, 622), hook_text, font=font, fill="#FFFFFF", anchor="mm")

canvas.save(thumb_path, quality=95)
print(f"Created Viral Split-Screen Thumbnail: {thumb_path}")

# 5. Optional Dubs & Facebook Square (when ENABLE_DUBS=1)
if os.getenv("ENABLE_DUBS", "0") == "1":
    for lang, lst in [("en", en_audio_list), ("es", es_audio_list)]:
        if not lst:
            continue
        txt_path = f"output/concat_{lang}.txt"
        mp3_out = f"output/full_dub_{lang}.mp3"
        with open(txt_path, "w") as f:
            f.write("\n".join(lst))
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", txt_path,
            "-c", "copy", mp3_out
        ], check=True)

    fb_master = "output/final_facebook_square.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", yt_master,
        "-vf", "split[bg][fg];[bg]scale=1080:1080:force_original_aspect_ratio=increase,crop=1080:1080,boxblur=20:5[bg_blur];[fg]scale=1080:-2[fg_scaled];[bg_blur][fg_scaled]overlay=(W-w)/2:(H-h)/2",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "copy", fb_master
    ], check=True)
    print(f"Created Facebook 1:1 Square Master: {fb_master}")

print("\nSUCCESS! Stage 5 Complete!")
