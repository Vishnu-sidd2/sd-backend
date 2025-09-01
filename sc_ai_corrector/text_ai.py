import openai
import base64
from decouple import config  # Securely load API keys from .env file

class OpenAIHelper:
    def __init__(self):
        """Initialize OpenAI Client with API Key"""
        self.client = openai.Client(api_key=config("OPENAI_API_KEY"))  # ✅ Updated Client Initialization

    def ask_gpt(self, image_path):
        """Analyzes an image using OpenAI GPT-4o for answer sheet evaluation."""
        try:
            # Read and encode the image in Base64
            with open(image_path, "rb") as image_file:
                base64_image = base64.b64encode(image_file.read()).decode("utf-8")

            # API request to analyze the image
            response = self.client.chat.completions.create(
                model="gpt-4o",  # ✅ Ensure the correct model is used
                messages=[
                    {"role": "system", "content": "You are an AI that evaluates answer sheets and provides scoring with improvement points."},
                    {"role": "user", "content": [
                        {"type": "text", "text": "Analyze this answer sheet, ignore watermarks, and give me total marks out of 10 (each question carries 2 marks). Also, suggest short improvement points."},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
                    ]}
                ],
                max_tokens=1000  # ✅ Adjust max tokens if needed
            )

            # Extract and return response content
            return response.choices[0].message.content

        except Exception as e:
            return f"Error: {e}"
        
    def ask_gpt_with_question_answer(self, question_path, answer_path):
        """Send both question and answer images to GPT-4o."""
        try:
            # Encode both images in base64
            with open(question_path, "rb") as qf:
                q_base64 = base64.b64encode(qf.read()).decode("utf-8")

            with open(answer_path, "rb") as af:
                a_base64 = base64.b64encode(af.read()).decode("utf-8")

            response = self.client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are an AI that evaluates student answers based on a given question paper. Score the answer out of 10 and give concise suggestions."},
                    {"role": "user", "content": [
                        {"type": "text", "text": "Evaluate the answer based on this question paper. Score out of 10 and give improvement points."},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{q_base64}"}},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{a_base64}"}}
                    ]}
                ],
                max_tokens=1000
            )

            return response.choices[0].message.content

        except Exception as e:
            return f"Error: {e}"


# # ✅ Example Usage
# ai_helper = OpenAIHelper()
# image_path = r"C:\Users\admin\Downloads\image_test.jpeg"  # Replace with actual image path
# result = ai_helper.ask_gpt(image_path)
# print("GPT-4o Answer Sheet Analysis:\n", result)
