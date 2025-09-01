import openai
import os
import requests
from decouple import config  # Load API Key
from gtts import gTTS  # Text-to-Speech for audio
from moviepy.editor import ImageClip, concatenate_videoclips, AudioFileClip
from moviepy.video.fx.all import resize
from django.conf import settings  # To use MEDIA_ROOT


class OpenAIHelper:
    def __init__(self):
        """Initialize OpenAI client with API key from environment variables."""
        self.api_key = config("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("❌ OPENAI_API_KEY is missing. Set it in your environment variables!")
        self.client = openai.OpenAI(api_key=self.api_key)

        # ✅ Create Folders to Save Files (This will be managed by MEDIA_ROOT in Django)
        self.IMAGE_FOLDER = "generated_images"
        self.AUDIO_FOLDER = "generated_audio"
        # Media folder will be handled via Django settings
        os.makedirs(self.IMAGE_FOLDER, exist_ok=True)
        os.makedirs(self.AUDIO_FOLDER, exist_ok=True)

    def ask_gpt(self, prompt, model="gpt-4-turbo", max_tokens=500, temperature=0.7):
        """Generates text response from OpenAI's GPT model."""
        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens,
                temperature=temperature
            )
            return response.choices[0].message.content.strip()
        except openai.OpenAIError as e:
            return f"OpenAI API Error: {e}"
        except Exception as e:
            return f"Error: {str(e)}"

    def generate_images(self, prompt, count=2):
        """Generates multiple images using OpenAI's DALL·E 3 and ensures no text appears in images."""
        try:
            print(f"🎨 Generating {count} images for: {prompt} ...")
            image_paths = []

            # Append text restriction to ensure NO TEXT in images
            refined_prompt = f"{prompt}. Create a [fun/playful/bright] [style] illustration of [topic]. Use [colors/details] to make it engaging for kids. The image should be [cartoonish/realistic/3D] and visually clear. No text, words, or labels—just visuals. Be specific to the class and make it child friendly."

            for i in range(count):
                response = self.client.images.generate(
                    model="dall-e-3",
                    prompt=refined_prompt,
                    n=1,
                    size="1024x1024"
                )

                image_url = response.data[0].url
                image_path = os.path.join(self.IMAGE_FOLDER, f"generated_image_{i+1}.jpg")

                # Download and save the image
                img_data = requests.get(image_url).content
                with open(image_path, "wb") as f:
                    f.write(img_data)

                image_paths.append(image_path)

            print(f"✅ Images saved at {image_paths}")
            return image_paths
        except Exception as e:
            print(f"❌ Error generating images: {e}")
            return None

    def generate_audio_description(self, prompt):
        """Uses GPT to generate a short narration for a video."""
        try:
            print("📝 Generating AI-based audio script...")
            response = self.client.chat.completions.create(
                model="gpt-4-turbo",
                messages=[{
                    "role": "user",
                    "content": f"Provide a concise, engaging, and direct explanation of '{prompt}'. The response should be in a storytelling style, suitable for a video script, lasting around 300 seconds when spoken. Do not describe an image—just explain the topic concisely, with proper grammar for text-to-speech conversion."
                }],
                max_tokens=1000,
                temperature=0.7
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"❌ Error generating AI script: {e}")
            return None

    def generate_audio(self, description):
        """Generates a voiceover and returns the path."""
        try:
            print("🎙️ Generating audio description...")
            output_audio = os.path.join(self.AUDIO_FOLDER, "explanation.mp3")
            tts = gTTS(text=description, lang="en")
            tts.save(output_audio)
            print(f"✅ Audio saved at {output_audio}")
            return output_audio
        except Exception as e:
            print(f"❌ Error generating audio: {e}")
            return None

    def create_video(self, image_paths, audio_path):
        """Creates a video with multiple images, zoom-in effects, fade transitions, and background audio."""
        try:
            print("🎬 Creating animated video...")

            # Use MEDIA_ROOT for saving the video
            output_video = os.path.join(settings.MEDIA_ROOT, "final_video.mp4")

            # Load audio duration
            audio_clip = AudioFileClip(audio_path)
            total_duration = audio_clip.duration
            duration_per_image = total_duration / len(image_paths)  # Split duration equally

            # Process images with zoom-in effect
            image_clips = []
            for image_path in image_paths:
                img_clip = ImageClip(image_path, duration=duration_per_image)
                img_clip = img_clip.resize(lambda t: 1 + 0.0002 * t)  # Gradual zoom
                image_clips.append(img_clip)

            # Combine image clips
            video_clip = concatenate_videoclips(image_clips, method="compose")

            # Set audio to video
            video_clip = video_clip.set_audio(audio_clip)

            # Export final video
            video_clip.write_videofile(output_video, fps=24, codec="libx264", audio_codec="aac")

            print(f"✅ Video saved at {output_video}")
            return output_video
        except Exception as e:
            print(f"❌ Error creating video: {e}")
            return None

    def generate_video_from_prompt(self, prompt):
        """
        ✅ Full process:
        - 1️⃣ Generate two images
        - 2️⃣ Generate AI-based text script (20 sec)
        - 3️⃣ Convert text to audio
        - 4️⃣ Animate images with zoom & fade transitions
        - 5️⃣ Create video

        Args:
            prompt (str): The input text.

        Returns:
            str: Path to the final video.
        """
        print(f"🚀 Processing: {prompt}")

        # 1️⃣ Generate Images (2 images)
        image_paths = self.generate_images(prompt, count=2)
        if not image_paths:
            return "❌ Image generation failed."

        # 2️⃣ Generate AI-powered Text Script (20 sec)
        audio_text = self.generate_audio_description(prompt)
        if not audio_text:
            return "❌ Audio script generation failed."

        # 3️⃣ Convert AI Text to Speech
        audio_path = self.generate_audio(audio_text)
        if not audio_path:
            return "❌ Audio generation failed."

        # 4️⃣ Create Video with Animation, Text Overlay
        video_path = self.create_video(image_paths, audio_path)
        if not video_path:
            return "❌ Video generation failed."

        return video_path
