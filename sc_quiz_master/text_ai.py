import openai
from decouple import config

class OpenAIHelper:
    def __init__(self):
        self.client = openai.Client(api_key=config("OPENAI_API_KEY"))  # ✅ Updated Client Initialization

    def ask_gpt(self, prompt):
        """Send a prompt to OpenAI GPT-4 API and get a response."""
        try:
            input_gpt_response="""
            You are an AI that generates quizzes based on text. if mathemical formualas are included then please put them in seperate lines"
            - Write **math, physics, and chemistry equations** separately in a different line using LaTeX format.
            - Use **double dollar signs only** to wrap all equations ($$...$$).
            - Do NOT use inline math or equations (for example, do not write $x^2$ inside a sentence).
            - Do NOT use \\[ \\] or \( \) or any other math or equation formatting.
            - Put each equation on its own line and keep it completely separate from text.
            - No equations or formulas in the same line
            - Even if it is a numerical question or formula based question where one expects the formula to be part of the statement don't add in the same line
            """
            response = self.client.chat.completions.create(  # ✅ Updated API Call
                model="gpt-4o",  # ✅ Ensure the correct model is used
                messages=[{"role": "system", "content": input_gpt_response},
                          {"role": "user", "content": prompt}],
                max_tokens=2000
            )
            return response.choices[0].message.content  # ✅ Correct response extraction
        except Exception as e:
            return f"Failed to generate quiz: {str(e)}"
