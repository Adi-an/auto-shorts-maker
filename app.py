import os
import re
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

st.set_page_config(page_title="Auto Shorts Video Factory Pro", page_icon="🎬", layout="centered")
st.title("🎬 Auto YouTube Shorts Factory (Pro)")
st.caption("High-converting affiliate Shorts in English, Kannada & Hindi — with custom scripts, 15s/30s pacing, and clean typography.")

with st.expander("1. Language, Voice & Video Length", expanded=True):
    groq_key = st.text_input("Paste Free Groq API Key", type="password", help="Get free at console.groq.com")
    col1, col2 = st.columns(2)
    with col1:
        language = st.selectbox("Video Language", ["English", "Kannada", "Hindi"])
    with col2:
        duration_mode = st.selectbox("Target Duration", ["15–20 Seconds (Fast Hook)", "28–32 Seconds (Detailed Review)"])

    voice_map = {
        "English": ["en-IN-PrabhatNeural (Male)", "en-IN-NeerjaNeural (Female)"],
        "Kannada": ["kn-IN-GaganNeural (Male)", "kn-IN-SapnaNeural (Female)"],
        "Hindi": ["hi-IN-MadhurNeural (Male)", "hi-IN-SwaraNeural (Female)"],
    }
    voice_label = st.selectbox("Pick AI Voice", voice_map[language])
    voice_choice = voice_label.split(" ")[0]
    voice_speed = st.select_slider("Voice Speed", options=["+0%", "+8%", "+15%", "+22%"], value="+15%")


with st.expander("2. Product Details & Affiliate Conversion Boosters", expanded=True):
    product_name = st.text_input("Product Name", placeholder="e.g. KENT Ultra 4L Air Fryer")
    c1, c2 = st.columns(2)
    with c1:
        price_deal = st.text_input("Offer Price", placeholder="e.g. Rs. 2,559")
    with c2:
        discount_tag = st.text_input("Discount / MRP Tag", placeholder="e.g. 22% OFF")
    key_benefit = st.text_input(
        "Top 2–3 Features / Problem Solved",
        placeholder="e.g. 80% less oil, 8 preset menus, 1600W fast cooking",
    )
    urgency_badge = st.selectbox(
        "Top Banner Hook",
        ["MEGA DEAL", "PRICE DROP", "MUST BUY", "BEST BUDGET PICK", "LIMITED OFFER"],
    )

with st.expander("3. Script Mode (Auto AI or Your Own Custom Script)", expanded=True):
    script_mode = st.radio(
        "Choose Script Source",
        ["Auto-Generate High-Converting Script (AI)", "Write / Edit My Own Script"],
        horizontal=True,
    )
    custom_script_text = ""
    if script_mode == "Write / Edit My Own Script":
        st.info("Tip: Write 4 to 6 short lines (one line per scene). Leave blank lines out.")
        custom_script_text = st.text_area(
            "Enter your exact voiceover lines (1 line = 1 video scene)",
            height=150,
            placeholder="Tired of oily snacks ruining your diet?\nMeet the KENT 4L Digital Air Fryer with 8 preset menus.\nIt cooks crispy fries with 80% less oil.\nGrab it today for just Rs. 2,559 — 22% off!\nTap the Shop button or link in bio before the price goes back up, and subscribe!",
        )

with st.expander("4. Visuals (Product Photos + Optional Action Clip)", expanded=True):
    uploaded_images = st.file_uploader(
        "Upload 2 to 5 Product Photos (JPG/PNG)",
        type=["jpg", "jpeg", "png"],
        accept_multiple_files=True,
    )
    uploaded_clip = st.file_uploader(
        "Optional: Upload a Short Product Demo Video (.mp4) to show product in use",
        type=["mp4", "mov"],
    )
    demo_video_url = st.text_input(
        "OR Paste a Product Demo YouTube Link (mutes original sound & mixes 4–6s action clip)",
        placeholder="https://www.youtube.com/watch?v=...",
    )

def strip_emojis(text):
    # Remove emoji characters that render as blank boxes [] in Linux PIL fonts
    return re.sub(r"[^\w\s₹.,!?%()\-:/&+|•'ಀ-೿ऀ-ॿ]", "", text).strip()

async def create_tts(text, voice, rate, out_path):
    communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
    await communicate.save(out_path)

def generate_ai_script(api_key, name, price, discount, benefit, lang, is_30s):
    client = Groq(api_key=api_key)
    scene_count = 6 if is_30s else 4
    word_target = "65-75 words total (about 28-30 seconds spoken)" if is_30s else "38-45 words total (about 16-18 seconds spoken)"

    lang_instruction = {
        "English": "Write natural, energetic Indian English.",
        "Kannada": "Write spoken lines in natural, conversational Kannada script (ಕನ್ನಡ) that sounds great in voiceover. Keep on-screen captions short (2-3 words) in clean English or Kannada.",
        "Hindi": "Write spoken lines in natural, conversational Hindi (Devanagari script) for voiceover. Keep on-screen captions short (2-3 words).",
    }[lang]

    prompt = f"""
    You are an expert Indian YouTube Shorts affiliate marketer who maximizes click-through rate (CTR) on the YouTube Shop button and Bio links.
    {lang_instruction}
    Target length: {word_target}.
    Do NOT use any emojis in captions or titles.

    Product: {name}
    Price: {price} ({discount})
    Features: {benefit}

    Return ONLY valid JSON with exactly {scene_count} scenes:
    {{
      "yt_title": "High-CTR YouTube Short title under 85 chars with #shorts #amazonfinds #flipkartfinds",
      "yt_description": "SEO description with product highlights, call to buy from Shop/Bio link, hashtags, and affiliate disclaimer",
      "pinned_comment": "Short persuasive pinned comment telling viewers where to click to buy",
      "scenes": [
        {{"spoken": "Scroll-stopping problem or curiosity hook", "caption": "2-4 WORD HOOK"}},
        {{"spoken": "Product demo & biggest benefit", "caption": "KEY BENEFIT"}}
      ]
    }}
    Make sure the second-to-last scene reveals the exact price ({price}) and discount ({discount}) with urgency, and the final scene tells viewers to tap the Shop button on screen or link in bio and subscribe.
    """
    res = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    return json.loads(res.choices[0].message.content)

def build_custom_scenes(api_key, raw_lines, name, price, discount, lang):
    lines = [l.strip() for l in raw_lines.strip().splitlines() if l.strip()]
    if not lines:
        return None
    client = Groq(api_key=api_key)
    prompt = f"""
    Convert these exact voiceover lines into JSON scenes with short 2-4 word punchy on-screen captions (no emojis), plus a YouTube title, description, and pinned comment.
    Keep the exact spoken lines unchanged!
    Lines: {json.dumps(lines, ensure_ascii=False)}
    Product: {name} | Price: {price} ({discount}) | Language: {lang}

    Return ONLY valid JSON:
    {{
      "yt_title": "Catchy title with #shorts",
      "yt_description": "Description with affiliate disclaimer",
      "pinned_comment": "Pinned comment CTA",
      "scenes": [
        {{"spoken": "exact line 1", "caption": "SHORT CAPTION 1"}}
      ]
    }}
    """
    res = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    return json.loads(res.choices[0].message.content)

def load_fonts(lang="English"):
    if lang == "Kannada":
        candidates = [
            "/usr/share/fonts/truetype/noto/NotoSansKannada-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansKannada-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    elif lang == "Hindi":
        candidates = [
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    else:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ]
    for fp in candidates:
        if os.path.exists(fp):
            return ImageFont.truetype(fp, 54), ImageFont.truetype(fp, 44), ImageFont.truetype(fp, 36)
    d = ImageFont.load_default()
    return d, d, d

def draw_banners(draw, caption, top_text, scene_idx, total_scenes, lang):
    font_big, font_price, font_sub = load_fonts(lang)
    clean_top = strip_emojis(top_text)
    clean_cap = strip_emojis(caption).upper()

    # Top Red Urgent Price Pill
    draw.rounded_rectangle([(90, 140), (990, 245)], radius=30, fill=(225, 25, 55, 245))
    draw.text((135, 168), clean_top[:34], font=font_price, fill=(255, 255, 255, 255))

    # Bottom High-Contrast Caption Box
    wrapped = "\n".join(textwrap.wrap(clean_cap, width=20))
    draw.rounded_rectangle([(80, 1320), (1000, 1540)], radius=28, fill=(15, 15, 15, 235))
    draw.text((125, 1355), wrapped, font=font_big, fill=(255, 230, 0, 255))

    # Bottom Shop & Subscribe Callout Bar (Clean text, no broken emoji boxes)
    if scene_idx >= total_scenes - 1:
        nudge = "TAP SHOP / BIO LINK  |  SUBSCRIBE"
        bar_fill = (255, 215, 0, 250)
    else:
        nudge = "LIMITED TIME OFFER  |  SUBSCRIBE"
        bar_fill = (255, 255, 255, 245)

    draw.rounded_rectangle([(120, 1575), (960, 1650)], radius=20, fill=bar_fill)
    draw.text((165, 1592), nudge, font=font_sub, fill=(10, 10, 10, 255))

def make_styled_frame(img_path, caption, top_text, scene_idx, total_scenes, lang, out_path):
    base = Image.open(img_path).convert("RGB")
    bg = base.resize((W, H)).filter(ImageFilter.GaussianBlur(38))
    dark_overlay = Image.new("RGBA", (W, H), (0, 0, 0, 75))
    bg = Image.alpha_composite(bg.convert("RGBA"), dark_overlay).convert("RGB")

    base.thumbnail((900, 900))
    px = (W - base.width) // 2
    py = (H - base.height) // 2 - 60
    bg.paste(base, (px, py))

    draw = ImageDraw.Draw(bg)
    draw_banners(draw, caption, top_text, scene_idx, total_scenes, lang)
    bg.save(out_path)

def make_video_overlay(caption, top_text, scene_idx, total_scenes, lang, out_path):
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw_banners(draw, caption, top_text, scene_idx, total_scenes, lang)
    overlay.save(out_path)

if st.button("🚀 Create Ready-to-Upload Short Now", use_container_width=True):
    if not (groq_key and product_name and price_deal and uploaded_images):
        st.error("Please enter your Groq API Key, Product Name, Price, and upload at least 1 product photo.")
    elif script_mode == "Write / Edit My Own Script" and not custom_script_text.strip():
        st.error("Please type your custom script lines or switch back to Auto-Generate Script.")
    else:
        with st.spinner("Generating script, AI voiceover, and rendering your vertical Short..."):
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
                    st.warning("Could not fetch that YouTube URL—using your uploaded product photos instead!")

            is_30s = "30" in duration_mode
            full_price = f"{price_deal} ({discount_tag})" if discount_tag.strip() else price_deal
            top_banner_text = f"{urgency_badge}: {full_price}"

            if script_mode == "Write / Edit My Own Script":
                data = build_custom_scenes(groq_key, custom_script_text, product_name, price_deal, discount_tag, language)
            else:
                data = generate_ai_script(
                    groq_key,
                    product_name,
                    price_deal,
                    discount_tag,
                    key_benefit or "Top trending deal online",
                    language,
                    is_30s,
                )

            scenes = data["scenes"]
            total_scenes = len(scenes)
            clips = []
            demo_cursor = 1.5

            for i, sc in enumerate(scenes):
                aud_file = f"work/aud_{i}.mp3"
                asyncio.run(create_tts(sc["spoken"], voice_choice, voice_speed, aud_file))
                audio = AudioFileClip(aud_file)
                dur = audio.duration

                # Use live video clip in middle scenes (Scene 2 and Scene 4 in 30s mode) if available
                use_video_here = (demo_clip is not None) and (i in [1, 3]) and (demo_clip.duration > dur + 0.5)
                if use_video_here:
                    if demo_cursor + dur > demo_clip.duration:
                        demo_cursor = 0.5
                    sub = demo_clip.subclip(demo_cursor, demo_cursor + dur).set_position(("center", "center"))
                    demo_cursor += dur
                    ov_file = f"work/ov_{i}.png"
                    make_video_overlay(sc["caption"], top_banner_text, i, total_scenes, language, ov_file)
                    ov_clip = ImageClip(ov_file).set_duration(dur)
                    vid_clip = CompositeVideoClip([sub, ov_clip], size=(W, H)).set_audio(audio)
                else:
                    frame_file = f"work/frame_{i}.png"
                    make_styled_frame(img_paths[i % len(img_paths)], sc["caption"], top_banner_text, i, total_scenes, language, frame_file)
                    vid_clip = (
                        ImageClip(frame_file)
                        .set_duration(dur)
                        .resize(lambda t: 1 + 0.04 * t)
                        .set_audio(audio)
                    )
                clips.append(vid_clip)

            final_out = "work/ready_short.mp4"
            final = concatenate_videoclips(clips, method="compose")
            final.write_videofile(final_out, fps=30, codec="libx264", audio_codec="aac", logger=None)

            if demo_clip is not None:
                demo_clip.close()

            st.success(f"✅ Ready! Final Video Length: {round(final.duration, 1)} seconds")
            st.video(final_out)

            with open(final_out, "rb") as f:
                st.download_button(
                    "⬇️ Download Ready MP4 Video",
                    f,
                    file_name=f"{product_name.replace(' ', '_')}_{language}_Short.mp4",
                    mime="video/mp4",
                    use_container_width=True,
                )

            st.subheader("📋 Ready-to-Paste YouTube Upload Details")
            st.text_input("1. YouTube Title", value=strip_emojis(data.get("yt_title", "")))
            st.text_area("2. YouTube Description (Paste your affiliate link inside)", value=data.get("yt_description", ""), height=140)
            st.text_input("3. Pinned Comment (Boosts Shop & Bio Clicks)", value=data.get("pinned_comment", ""))
