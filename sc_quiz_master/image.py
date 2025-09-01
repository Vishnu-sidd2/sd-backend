import openai
import base64
from decouple import config  # Securely load API keys from .env file

# Load OpenAI API Key
api_key = config("OPENAI_API_KEY")  # Ensure API key is stored in a .env file

# Initialize OpenAI Client
client = openai.OpenAI(api_key=api_key)

def analyze_image(image_path):
    """Analyzes an image using OpenAI GPT-4o."""
    try:
        # Read and encode the image in Base64
        with open(image_path, "rb") as image_file:
            base64_image = base64.b64encode(image_file.read()).decode("utf-8")

        # API request to analyze the image
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an AI that analyzes images."},
                {"role": "user", "content": [
                    {"type": "text", "text": "Analyze this answer sheet , ignore watermarks and give me total marks out of 10 each carry 2 marks and give improvement points short one"},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
                ]}
            ]
        )

        # Extract and return response content
        return response.choices[0].message.content

    except Exception as e:
        return f"Error: {e}"

# Example Usage
image_path = r"C:\Project\testcases\S002.jpg"  # Replace with your image path
result = analyze_image(image_path)
print("GPT-4o Image Analysis:\n", result)
