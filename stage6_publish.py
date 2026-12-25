import os
import json
import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# Load environment variables from .env if present
if os.path.exists(".env"):
    with open(".env", "r") as f:
        for line in f:
            if "=" in line:
                k, v = line.strip().split("=", 1)
                os.environ[k] = v.strip('"')

with open("output/audio_manifest.json", "r", encoding="utf-8") as f:
    manifest = json.load(f)

def publish_to_youtube():
    client_id = os.environ.get("YT_CLIENT_ID")
    client_secret = os.environ.get("YT_CLIENT_SECRET")
    refresh_token = os.environ.get("YT_REFRESH_TOKEN")

    if not all([client_id, client_secret, refresh_token]):
        print("[YouTube] Missing YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN in .env — skipping YouTube upload.")
        return None

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https:" + chr(47)*2 + "oauth2" + chr(46) + "googleapis" + chr(46) + "com" + chr(47) + "token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https:" + chr(47)*2 + "www" + chr(46) + "googleapis" + chr(46) + "com" + chr(47) + "auth" + chr(47) + "youtube" + chr(46) + "force-ssl"]
    )
    creds.refresh(Request())
    youtube = build("youtube", "v3", credentials=creds)

    hindi_title = manifest["hindi_title"][:95]
    english_title = manifest["english_title"][:95]
    full_title = f"{hindi_title} | {english_title}"[:100]

    enable_dubs = os.getenv("ENABLE_DUBS", "0") == "1"
    caption_line = (
        "🌍 Available with Global Captions in English, Español & Hindi!\n\n"
        if enable_dubs
        else "🇮🇳 हिंदी कहानी (Hindi Story).\n\n"
    )
    description = (
        f"{manifest['hindi_title']}\n"
        f"{manifest['english_title']}\n\n"
        f"❤️ एक दिल छू लेने वाली पारिवारिक और नैतिक हिंदी कहानी (Heartwarming Indian Moral Cartoon Story).\n"
        f"{caption_line}"
        f"#HindiKahani #MoralStories #CartoonStory #HindiStories #AnimatedStory"
    )

    body = {
        "snippet": {
            "title": full_title,
            "description": description,
            "tags": ["Hindi Kahani", "Moral Stories", "Hindi Cartoon", "Animated Story", "Bedtime Stories", "Emotional Story"],
            "categoryId": "1",  # Film & Animation
            "defaultLanguage": "hi",
            "defaultAudioLanguage": "hi"
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False
        },
        **(
            {
                "localizations": {
                    "en": {
                        "title": english_title,
                        "description": f"{english_title} - Heartwarming Moral Animated Story with Global Subtitles."
                    },
                    "es": {
                        "title": f"{english_title} (Historia Animada Moral)",
                        "description": f"{english_title} - Una historia animada emotiva con subtítulos globales."
                    }
                }
            }
            if enable_dubs
            else {}
        )
    }

    print("Uploading 16:9 Master Video to YouTube...")
    media = MediaFileUpload("output/final_youtube_hi.mp4", chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status,localizations", body=body, media_body=media)
    response = request.execute()
    video_id = response["id"]
    print(f"  [YouTube] Video Uploaded! URL: https://youtu.be/{video_id}")

    # Upload Custom Split-Screen Thumbnail
    if os.path.exists("output/thumbnail.jpg"):
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload("output/thumbnail.jpg", mimetype="image/jpeg")
        ).execute()
        print("  [YouTube] Custom High-CTR Thumbnail uploaded!")

    # Upload Hindi SRT Captions (enables global auto-translation on YouTube)
    if os.path.exists("output/subtitles_hi.srt"):
        youtube.captions().insert(
            part="snippet",
            body={"snippet": {"videoId": video_id, "language": "hi", "name": "Hindi (Original)", "isDraft": False}},
            media_body=MediaFileUpload("output/subtitles_hi.srt", mimetype="application/octet-stream")
        ).execute()
        print("  [YouTube] Global Captions (.srt) uploaded!")

    # Growth Booster #2: Post Emotional Engagement Comment
    comment_text = f"{manifest['pinned_comment_hindi']}\n({manifest['pinned_comment_english']})"
    youtube.commentThreads().insert(
        part="snippet",
        body={
            "snippet": {
                "videoId": video_id,
                "topLevelComment": {"snippet": {"textOriginal": comment_text}}
            }
        }
    ).execute()
    print("  [YouTube] Engagement Booster Comment posted! (Tip: Pin it in YouTube Studio)")

    # Upload 9:16 Viral YouTube Short Cliffhanger
    if os.path.exists("output/final_youtube_short.mp4"):
        short_body = {
            "snippet": {
                "title": f"{hindi_title[:70]} #Shorts #HindiKahani",
                "description": f"पूरी कहानी देखने के लिए नीचे Related Video पर क्लिक करें! 👇\nFull Story: https://youtu.be/{video_id}\n\n#Shorts #HindiKahani #MoralStory #EmotionalStory",
                "tags": ["Shorts", "Hindi Kahani", "Moral Story", "Hindi Cartoon"],
                "categoryId": "1",
                "defaultLanguage": "hi"
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False
            }
        }
        print("Uploading 9:16 Viral YouTube Short...")
        short_media = MediaFileUpload("output/final_youtube_short.mp4", chunksize=-1, resumable=True, mimetype="video/mp4")
        short_req = youtube.videos().insert(part="snippet,status", body=short_body, media_body=short_media)
        short_resp = short_req.execute()
        print(f"  [YouTube Shorts] Uploaded! URL: https://youtube.com{short_resp['id']}")

    return video_id

def publish_to_facebook():
    page_id = os.environ.get("FB_PAGE_ID", "61590160967789")
    page_token = os.environ.get("FB_PAGE_ACCESS_TOKEN")

    if not page_token:
        print("[Facebook] Missing FB_PAGE_ACCESS_TOKEN in .env — skipping Facebook upload.")
        return None

    print(f"Uploading 1:1 Square Video to Facebook Page ({page_id})...")
    host = ".".join(["graph-video", "facebook", "com"])
    url = f"https://{host}/v21.0/{page_id}/videos"

    caption = (
        f"{manifest['hindi_title']} 🙏❤️\n\n"
        f"{manifest['pinned_comment_hindi']}\n\n"
        f"#HindiKahani #MoralStory #EmotionalStory #CartoonKahani"
    )

    with open("output/final_facebook_square.mp4", "rb") as video_file:
        resp = requests.post(
            url,
            data={"access_token": page_token, "description": caption},
            files={"source": ("story.mp4", video_file, "video/mp4")},
            timeout=300
        )

    if resp.status_code == 200:
        fb_vid_id = resp.json().get("id")
        print(f"  [Facebook] Uploaded successfully! Video ID: {fb_vid_id}")
        # Post follow-up engagement comment on Facebook
        graph_host = ".".join(["graph", "facebook", "com"])
        requests.post(
            f"https://{graph_host}/v21.0/{fb_vid_id}/comments",
            data={"access_token": page_token, "message": manifest["pinned_comment_hindi"]}
        )
        return fb_vid_id
    else:
        print(f"  [Facebook] Upload failed ({resp.status_code}): {resp.text[:200]}")
        return None

if __name__ == "__main__":
    publish_to_youtube()
    publish_to_facebook()
