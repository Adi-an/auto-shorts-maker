import os
import json
import asyncio
import textwrap
import PIL.Image
if not hasattr(PIL.Image, "ANTIALIAS"):
    PIL.Image.ANTIALIAS = PIL.Image.Resampling.LANCZOS

import streamlit as st
import edge_tts
import yt_dlp
from groq import Groq
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from moviepy.editor import (
    ImageClip,
    VideoFileClip,
    AudioFileClip,
    CompositeVideoClip,
    concatenate_videoclips,
)

W, H = 1080, 1920

st.set_page_config(page_title="Auto Shorts Video Factory", page_icon="🎬", layout="centered")
st.title("🎬 Auto YouTube Shorts Video Factory")
st.caption("Upload product photos + optional clip -> Get a ready-to-upload Short that converts viewers into buyers!")

with st.expander("1. Setup Keys & Voice", expanded=True):
    groq_key = st.text_input("Paste Free Groq API Key", type="password", help="Get free at console.groq.com")
    voice_choice = st.selectbox(
        "Pick AI Voice",
        [
            "en-IN-PrabhatNeural",  # Energetic Indian Male
            "en-IN-NeerjaNeural",   # Clear Indian Female
            "hi-IN-MadhurNeural",   # Hindi Male
            "hi-IN-SwaraNeural",    # Hindi Female
        ],
    )

with st.expander("2. Product Details (To Attract Buyers)", expanded=True):
    product_name = st.text_input("Product Name", placeholder="e.g. KENT Ultra 4L Air Fryer")
    price_deal = st.text_input("Price & Discount Badge", placeholder="e.g. ₹2,920 (55% OFF)")
    key_benefit = st.text_input(
        "Main Problem It Solves (1 short line)",
        placeholder="e.g. Crispy fries & samosas with 80% less oil",
    )

with st.expander("3. Visuals (Photos + Optional Video Clip)", expanded=True):
    uploaded_images = st.file_uploader(
        "Upload 2 to 4 Product Photos (JPG/PNG)",
        type=["jpg", "jpeg", "png"],
        accept_multiple_files=True,
    )
    uploaded_clip = st.file_uploader(
        "Optional: Upload a Short Product Demo Video (.mp4) from your phone/PC",
        type=["mp4", "mov"],
    )
    demo_video_url = st.text_input(
        "OR Paste a Product Demo YouTube Link (we grab 3-4 seconds & mute original audio)",
        placeholder="https://www.youtube.com/watch?v=...",
    )

async def create_tts(text, voice, out_path):
    communicate = edge_tts.Communicate(text, voice=voice, rate="+12%")
    await communicate.save(out_path)

def generate_high_converting_script(api_key, name, price, benefit):
    client = Groq(api_key=api_key)
    prompt = f"""
    You are a top Indian YouTube Shorts affiliate creator. Write a super catchy, fast-paced 16-second script that makes viewers stop scrolling, subscribe, and click the Shop/Bio link to buy.

    Product: {name}
    Deal Price: {price}
    Benefit: {benefit}

    Return ONLY valid JSON with exactly 4 scenes:
    {{
      "yt_title": "Catchy viral title under 85 chars with #shorts #amazonfinds #flipkartfinds",
      "yt_description": "Engaging description with bullet points, call to buy, hashtags, and affiliate disclaimer",
      "scenes": [
        {{"spoken": "2-3 second scroll-stopping problem hook", "caption": "3-4 WORD HOOK"}},
        {{"spoken": "4-5 second exciting demo of main benefit", "caption": "MAIN BENEFIT"}},
        {{"spoken": "4 second urgent price & discount reveal for {price}", "caption": "{price}"}},
        {{"spoken": "3-4 second strong CTA: Tap Shop or Link in Bio before deal ends, and subscribe for daily deals!", "caption": "TAP SHOP / BIO 👇"}}
      ]
    }}
    """
    res = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    return json.loads(res.choices[0].message.content)

def load_fonts():
    font_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]
    for fp in font_paths:
        if os.path.exists(fp):
            return ImageFont.truetype(fp, 56), ImageFont.truetype(fp, 46), ImageFont.truetype(fp, 38)
    default = ImageFont.load_default()
    return default, default, default

def make_styled_frame(img_path, caption, price, scene_idx, out_path):
    base = Image.open(img_path).convert("RGB")
    bg = base.resize((W, H)).filter(ImageFilter.GaussianBlur(38))

    # Darken background slightly so product pops
    dark_overlay = Image.new("RGBA", (W, H), (0, 0, 0, 75))
    bg = Image.alpha_composite(bg.convert("RGBA"), dark_overlay).convert("RGB")

    # Place crisp product photo in center card
    base.thumbnail((900, 900))
    px = (W - base.width) // 2
    py = (H - base.height) // 2 - 60
    bg.paste(base, (px, py))

    draw = ImageDraw.Draw(bg)
    font_big, font_price, font_sub = load_fonts()

    # Top Red Urgent Price Pill
    draw.rounded_rectangle([(110, 140), (970, 245)], radius=30, fill=(225, 25, 55))
    draw.text((155, 168), f"🔥 DEAL: {price}", font=font_price, fill=(255, 255, 255))

    # Bottom High-Contrast Caption Box
    wrapped = "\n".join(textwrap.wrap(caption.upper(), width=20))
    draw.rounded_rectangle([(80, 1320), (1000, 1540)], radius=28, fill=(15, 15, 15))
    draw.text((130, 1355), wrapped, font=font_big, fill=(255, 230, 0))

    # Subscribe & Shop Nudge Bar at Bottom
    nudge = "👉 Tap Shop / Bio Link  •  Subscribe 🔔" if scene_idx == 3 else "⚡ Limited Time Deal  •  Subscribe 🔔"
    draw.rounded_rectangle([(140, 1575), (940, 1650)], radius=20, fill=(255, 255, 255))
    draw.text((185, 1592), nudge, font=font_sub, fill=(10, 10, 10))

    bg.save(out_path)

def make_video_overlay(caption, price, scene_idx, out_path):
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font_big, font_price, font_sub = load_fonts()

    draw.rounded_rectangle([(110, 140), (970, 245)], radius=30, fill=(225, 25, 55, 245))
    draw.text((155, 168), f"🔥 DEAL: {price}", font=font_price, fill=(255, 255, 255, 255))

    wrapped = "\n".join(textwrap.wrap(caption.upper(), width=20))
    draw.rounded_rectangle([(80, 1320), (1000, 1540)], radius=28, fill=(15, 15, 15, 230))
    draw.text((130, 1355), wrapped, font=font_big, fill=(255, 230, 0, 255))

    nudge = "👉 Tap Shop / Bio Link  •  Subscribe 🔔" if scene_idx == 3 else "⚡ Limited Time Deal  •  Subscribe 🔔"
    draw.rounded_rectangle([(140, 1575), (940, 1650)], radius=20, fill=(255, 255, 255, 240))
    draw.text((185, 1592), nudge, font=font_sub, fill=(10, 10, 10, 255))

    overlay.save(out_path)

if st.button("🚀 Create Ready-to-Upload Short Now", use_container_width=True):
    if not (groq_key and product_name and price_deal and uploaded_images):
        st.error("Please fill in your Groq API Key, Product Name, Price, and upload at least 1 product image.")
    else:
        with st.spinner("Creating script, recording AI voice, and editing your Short (takes ~20-30 seconds)..."):
            os.makedirs("work", exist_ok=True)
            img_paths = []
            for idx, file in enumerate(uploaded_images):
                p = f"work/img_{idx}.png"
                with open(p, "wb") as f:
                    f.write(file.getbuffer())
                img_paths.append(p)

            demo_clip = None
            if uploaded_clip is not None:
                clip_path = "work/uploaded_demo.mp4"
                with open(clip_path, "wb") as f:
                    f.write(uploaded_clip.getbuffer())
                demo_clip = VideoFileClip(clip_path).without_audio().resize(width=W)
            elif demo_video_url.strip():
                try:
                    ydl_opts = {
                        "format": "best[height<=720][ext=mp4]/best[ext=mp4]",
                        "outtmpl": "work/yt_demo.mp4",
                        "quiet": True,
                    }
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        ydl.download([demo_video_url.strip()])
                    demo_clip = VideoFileClip("work/yt_demo.mp4").without_audio().resize(width=W)
                except Exception:
                    st.warning("Could not download from that YouTube URL—using your uploaded product images instead!")

            data = generate_high_converting_script(
                groq_key,
                product_name,
                price_deal,
                key_benefit or "Best budget deal online right now",
            )
            scenes = data["scenes"]
            clips = []

            for i, sc in enumerate(scenes):
                aud_file = f"work/aud_{i}.mp3"
                asyncio.run(create_tts(sc["spoken"], voice_choice, aud_file))
                audio = AudioFileClip(aud_file)
                dur = audio.duration

                # Mix live demo video clip into Scene 2 (index 1) if available
                if i == 1 and demo_clip is not None and demo_clip.duration > dur + 1:
                    start_t = min(2.0, max(0.0, demo_clip.duration - dur - 0.5))
                    sub = demo_clip.subclip(start_t, start_t + dur).set_position(("center", "center"))
                    ov_file = f"work/ov_{i}.png"
                    make_video_overlay(sc["caption"], price_deal, i, ov_file)
                    ov_clip = ImageClip(ov_file).set_duration(dur)
                    vid_clip = CompositeVideoClip([sub, ov_clip], size=(W, H)).set_audio(audio)
                else:
                    frame_file = f"work/frame_{i}.png"
                    make_styled_frame(img_paths[i % len(img_paths)], sc["caption"], price_deal, i, frame_file)
                    vid_clip = (
                        ImageClip(frame_file)
                        .set_duration(dur)
                        .resize(lambda t: 1 + 0.045 * t)
                        .set_audio(audio)
                    )
                clips.append(vid_clip)

            final_out = "work/ready_short.mp4"
            final = concatenate_videoclips(clips, method="compose")
            final.write_videofile(final_out, fps=30, codec="libx264", audio_codec="aac", logger=None)

            if demo_clip is not None:
                demo_clip.close()

            st.success("✅ Your Short is ready! Download it below and upload to YouTube.")
            st.video(final_out)

            with open(final_out, "rb") as f:
                st.download_button(
                    "⬇️ Download Ready MP4 Video",
                    f,
                    file_name=f"{product_name.replace(' ', '_')}_Short.mp4",
                    mime="video/mp4",
                    use_container_width=True,
                )

            st.subheader("📋 Copy-Paste Title & Description for YouTube")
            st.text_input("YouTube Title", value=data["yt_title"])
            st.text_area("YouTube Description (Add your affiliate link inside)", value=data["yt_description"], height=160)
