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
print(f"Assembling {len(scenes)} scenes into YouTube (16:9), YouTube Short (9:16), and Facebook (1:1) masters...")

# 1. Build per-scene video+audio segments for Hindi master & full audio tracks for EN/ES
os.makedirs("output/segments", exist_ok=True)
concat_list_hi = []
en_audio_list = []
es_audio_list = []

def format_srt_time(seconds):
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"

srt_lines = []
current_time = 0.0

for scene in scenes:
    num = scene["scene_number"]
    clip_path = f"output/clips/scene_{num:02d}.mp4"
    hi_audio = scene["audio"]["hi"]["file"]
    hi_dur = scene["audio"]["hi"]["duration"]
    seg_path = f"output/segments/seg_{num:02d}.mp4"

    # Mux video clip + Hindi dialogue audio
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", clip_path, "-i", hi_audio,
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", seg_path
    ]
    subprocess.run(cmd, check=True)
    concat_list_hi.append(f"file '{os.path.abspath(seg_path)}'")

    # Build SRT subtitle entry (used by YouTube/Facebook CC for global auto-translate)
    start_ts = format_srt_time(current_time)
    end_ts = format_srt_time(current_time + hi_dur)
    srt_lines.append(f"{num}\n{start_ts} --> {end_ts}\n{scene['hindi_dialogue']}\n")
    current_time += hi_dur

    # Collect EN and ES audio files for full dubbed tracks
    if 'en' in scene['audio']:
        en_audio_list.append(f"file '{os.path.abspath(scene['audio']['en']['file'])}'")
    if 'es' in scene['audio']:
        es_audio_list.append(f"file '{os.path.abspath(scene['audio']['es']['file'])}'")

# Write concat lists and SRT subtitles
with open("output/concat_hi.txt", "w") as f:
    f.write("\n".join(concat_list_hi))

with open("output/subtitles_hi.srt", "w", encoding="utf-8") as f:
    f.write("\n".join(srt_lines))

# 2. Concatenate Raw Voice Master & Mix Emotional Background Music (BGM)
raw_yt_master = "output/raw_youtube_hi.mp4"
yt_master = "output/final_youtube_hi.mp4"

subprocess.run([
    "ffmpeg", "-y", "-loglevel", "error",
    "-f", "concat", "-safe", "0", "-i", "output/concat_hi.txt",
    "-c", "copy", raw_yt_master
], check=True)

# Check if user placed custom MP3s in assets/music/; otherwise synthesize a warm $0 ambient cinematic drone
music_files = sorted(glob.glob("assets/music/*.mp3") + glob.glob("assets/music/*.wav"))
bgm_path = "output/ambient_bgm.m4a"

if music_files:
    bgm_source = music_files[0]
else:
    # Synthesize warm soothing cinematic pad using FFmpeg sine harmonics ($0, works offline & in GitHub Actions)
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", "sine=frequency=174:sample_rate=44100",
        "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=44100",
        "-f", "lavfi", "-i", "sine=frequency=261.63:sample_rate=44100",
        "-filter_complex", "[0:a][1:a][2:a]amix=inputs=3:duration=first,lowpass=f=380,volume=0.35[out]",
        "-map", "[out]", "-t", str(int(current_time) + 5),
        "-c:a", "aac", "-b:a", "128k", bgm_path
    ], check=True)
    bgm_source = bgm_path

# Mix voiceover (100%) + soft background music bed (12%) into final YouTube master
subprocess.run([
    "ffmpeg", "-y", "-loglevel", "error",
    "-i", raw_yt_master,
    "-stream_loop", "-1", "-i", bgm_source,
    "-filter_complex", "[0:a]volume=1.0[voice];[1:a]volume=0.12[bgm];[voice][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]",
    "-map", "0:v", "-map", "[aout]",
    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
    "-shortest", yt_master
], check=True)
print(f"Created YouTube 16:9 Master with Background Music: {yt_master}")

# 3. Concatenate Full English & Spanish Dubbed Audio Tracks
if os.getenv('ENABLE_DUBS', '0') == '1':
    for lang, lst in [("en", en_audio_list), ("es", es_audio_list)]:
        txt_path = f"output/concat_{lang}.txt"
        mp3_out = f"output/full_dub_{lang}.mp3"
        with open(txt_path, "w") as f:
            f.write("\n".join(lst))
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", txt_path,
            "-c", "copy", mp3_out
        ], check=True)
    print("Created full English & Spanish dubbed audio tracks (output/full_dub_en.mp3, output/full_dub_es.mp3)")

    # 4. Create 1:1 Square Facebook Master (1080x1080 with blurred background fill)
    fb_master = "output/final_facebook_square.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", yt_master,
        "-vf", "split[bg][fg];[bg]scale=1080:1080:force_original_aspect_ratio=increase,crop=1080:1080,boxblur=20:5[bg_blur];[fg]scale=1080:-2[fg_scaled];[bg_blur][fg_scaled]overlay=(W-w)/2:(H-h)/2",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "copy", fb_master
    ], check=True)
    print(f"Created Facebook 1:1 Square Master: {fb_master}")

    # 5. Create 9:16 Viral YouTube Short Cliffhanger (1080x1920, ~45 seconds from mid-story crisis)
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

    # 6. Generate High-CTR Split-Screen Viral Thumbnail (1280x720)
    thumb_path = "output/thumbnail.jpg"
    img_left = Image.open("output/images/scene_01.jpg").resize((640, 720))
    # Pick dramatic Act 3 crisis frame (~55% through the story) for the right side
    mid_idx = max(2, int(len(scenes) * 0.55))
    right_file = f"output/images/scene_{mid_idx:02d}.jpg" if os.path.exists(f"output/images/scene_{mid_idx:02d}.jpg") else "output/images/scene_02.jpg"
    img_right = Image.open(right_file).resize((640, 720))

    canvas = Image.new("RGB", (1280, 720))
    canvas.paste(img_left, (0, 0))
    canvas.paste(img_right, (640, 0))

    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, 1279, 719], outline="#FFD700", width=16)
    draw.line([(640, 0), (640, 720)], fill="#FFFFFF", width=10)

    draw.rectangle([40, 560, 1240, 685], fill="#D90429", outline="#FFD700", width=6)
    font_path = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"
    font = ImageFont.truetype(font_path, 58) if os.path.exists(font_path) else ImageFont.load_default()
    hook_text = script_data.get("thumbnail_hindi_text") or manifest.get("thumbnail_hindi_text", "गरीब की अनोखी कहानी")
    draw.text((640, 622), hook_text, font=font, fill="#FFFFFF", anchor="mm")

    canvas.save(thumb_path, quality=95)
    print(f"Created Viral Thumbnail: {thumb_path}")
    print("\nSUCCESS! Stage 5 Complete. All masters (16:9 YouTube, 9:16 Short, 1:1 Facebook, Thumbnail) are ready!")
