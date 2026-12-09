import sys
import subprocess

STAGES = [
    ("Stage 1: Topic Selection", "stage1_topic.py"),
    ("Stage 2: Multi-Language Script", "stage2_script.py"),
    ("Stage 3: Multi-Voice Audio", "stage3_audio.py"),
    ("Stage 4: Animated Character Visuals", "stage4_visuals.py"),
    ("Stage 5: Master Video & Short Assembly", "stage5_assemble.py"),
    ("Stage 6: YouTube & Facebook Publishing", "stage6_publish.py"),
]

print("==========================================================")
print("   DIL SE STORIES - VIRAL HINDI KAHANI AI AGENT PIPELINE   ")
print("==========================================================")

for label, script_file in STAGES:
    print(f"\n>>> STARTING {label} ({script_file})...")
    result = subprocess.run([sys.executable, script_file])
    if result.returncode != 0:
        print(f"\n[ERROR] {label} failed with exit code {result.returncode}. Stopping pipeline.")
        sys.exit(result.returncode)

print("\n==========================================================")
print("   ALL 6 STAGES COMPLETED SUCCESSFULLY!                   ")
print("==========================================================")
