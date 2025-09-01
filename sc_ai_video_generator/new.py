import openai
import os
import requests
from decouple import config  # Load API Key
from gtts import gTTS  # Text-to-Speech for audio
from moviepy.editor import ImageClip, AudioFileClip

# ✅ Load OpenAI API Key
API_KEY = config("OPENAI_API_KEY", default=None)
if not API_KEY:
    raise ValueError("❌ OPENAI_API_KEY is missing. Set it in your environment variables!")

# ✅ Set up OpenAI client
client = openai.OpenAI(api_key=API_KEY)

# ✅ Create Folders to Save Files
IMAGE_FOLDER = "generated_images"
AUDIO_FOLDER = "generated_audio"
VIDEO_FOLDER = "generated_videos"
os.makedirs(IMAGE_FOLDER, exist_ok=True)
os.makedirs(AUDIO_FOLDER, exist_ok=True)
os.makedirs(VIDEO_FOLDER, exist_ok=True)

def generate_image(prompt):
    """Generates an image using OpenAI's DALL·E 3 and returns the image path."""
    try:
        print(f"🎨 Generating image for: {prompt} ...")

        response = client.images.generate(
            model="dall-e-3",
            prompt=prompt,
            n=1,
            size="1024x1024"
        )

        image_url = response.data[0].url  # Fetch the image URL
        image_path = os.path.join(IMAGE_FOLDER, "generated_image.jpg")

        # Download and save the image
        img_data = requests.get(image_url).content
        with open(image_path, "wb") as f:
            f.write(img_data)

        print(f"✅ Image saved at {image_path}")
        return image_path

    except Exception as e:
        print(f"❌ Error generating image: {e}")
        return None

def generate_audio_description(prompt):
    """Uses OpenAI's GPT to generate a short narration for the image."""
    try:
        print("📝 Generating AI-based audio script...")

        response = client.chat.completions.create(
            model="gpt-4-turbo",
            messages=[{"role": "user", "content": f"Explain '{prompt}' in a simple and engaging way, suitable for a short 1-minute narration."}],
            max_tokens=100,
            temperature=0.7
        )

        return response.choices[0].message.content.strip()

    except Exception as e:
        print(f"❌ Error generating AI script: {e}")
        return None

def generate_audio(description):
    """Generates a voiceover describing the image and returns the path."""
    try:
        print("🎙️ Generating audio description...")
        output_audio = os.path.join(AUDIO_FOLDER, "explanation.mp3")

        tts = gTTS(text=description, lang="en")
        tts.save(output_audio)
        print(f"✅ Audio saved at {output_audio}")

        return output_audio

    except Exception as e:
        print(f"❌ Error generating audio: {e}")
        return None

def create_video(image_path, audio_path):
    """Creates a video with an image and background audio using moviepy."""
    try:
        print("🎬 Creating video with image and background audio...")

        output_video = os.path.join(VIDEO_FOLDER, "final_video.mp4")

        # Load image
        image_clip = ImageClip(image_path)

        # Load audio
        audio_clip = AudioFileClip(audio_path)

        # Set video duration same as audio
        image_clip = image_clip.set_duration(audio_clip.duration)

        # Set audio to video
        video = image_clip.set_audio(audio_clip)

        # Export final video
        video.write_videofile(output_video, fps=24, codec="libx264", audio_codec="aac")

        print(f"✅ Video saved at {output_video}")

    except Exception as e:
        print(f"❌ Error creating video: {e}")

# 🏁 Main Execution
if __name__ == "__main__":
    user_prompt = input("🎨 Enter an image description: ")

    # Generate Image
    image_path = generate_image(user_prompt)

    if image_path:
        # Generate AI-powered Audio Script
        audio_description = generate_audio_description(user_prompt)

        if audio_description:
            audio_path = generate_audio(audio_description)

            if audio_path:
                # Create Video
                create_video(image_path, audio_path)
