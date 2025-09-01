import requests
import base64
from io import BytesIO
from decouple import config  # Load API keys from .env
from PIL import Image
from openai import OpenAI # Import the OpenAI library

class OpenAIHelper:
    def __init__(self):
        """Initialize with OpenRouter API Key and DeepSeek model."""
        self.api_key = config("DEEPSEEK_API_KEY") 
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=self.api_key,
        )
        # --- CRITICAL CHANGE HERE ---
        # Update the model name to the one provided by OpenRouter documentation
        self.model = "openai/gpt-4o"

    def get_response(self, prompt):
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        return response.choices[0].message.content
        # --- END CRITICAL CHANGE ---

    def _prepare_images(self, image_buffers):
        """Convert image buffers (BytesIO objects) to base64 strings for API"""
        images_base64 = []
        for img_buffer in image_buffers:
            img_buffer.seek(0) # Ensure the buffer is at the beginning
            image = Image.open(img_buffer)
            buffered = BytesIO()
            image.save(buffered, format="PNG") # Save as PNG for consistent base64 encoding
            images_base64.append(
                {"type": "image_url", "image_url": f"data:image/png;base64,{base64.b64encode(buffered.getvalue()).decode('utf-8')}"}
            )
        return images_base64

    def _build_messages(self, system_prompt, content_data):
        """Construct the messages payload for the chat completion API."""
        messages = [{"role": "system", "content": system_prompt}]
        
        user_content = [{"type": "text", "text": "Analyze the provided student answer sheet. Evaluate, score, and suggest improvements. Follow the format strictly."}]
        
        # Handle images if provided
        if 'image_buffers' in content_data and content_data['image_buffers']:
            user_content.extend(self._prepare_images(content_data['image_buffers']))
        
        # Handle text content if provided
        if 'text_content' in content_data and content_data['text_content']:
            user_content.append({"type": "text", "text": f"Extracted text content:\n{content_data['text_content']}"})
        
        messages.append({"role": "user", "content": user_content})
        return messages

    def analyze_qna_single_file_ai(self, content_data):
        """
        Analyzes a question & answer sheet from a single file (image and/or text)
        using the DeepSeek model via OpenRouter API.
        """
        system_prompt = """
            You are an AI assistant that evaluates student answers based on provided questions and answers.
            For each question, assign a score out of the total marks and provide detailed feedback.
            Return your response in **EXACTLY** the following format for each question:
            We may also get MCQ's, essay types and numerical questions so validate accordingly.
            We may also get OMR sheets with marked bubbles so compare question with colored answer properly.
            ---
            For **Multiple Choice Questions (MCQs)**:
            - See here only one file will be uploaded with question and student answer in the same.
            - **Caution** Student answer may be different answer from actual, as acutuals are not provided.
            - **Caution** models is for some reason making the correct anwert as student answer. student answer get from the image or file and correct answer using model or internet.

            - **Example:**
            Evaluate the following MCQ.
            Question: What is the powerhouse of the cell?
            Options:
            A. Nucleus  
            B. Mitochondria  
            C. Ribosome  
            D. Golgi apparatus
            gemini should get the correct answer then check with student answer which may be ticking or writing 2 b or 2b mitocondria.
            Do a proper reasoning give answers which have to be concise. Check with student selected answer.
            - Students may simply use a **tick** or **fill the OMR** or **underline it** that is the student answer select the option as student answer.
            - Correct answer get from the **model** as actuals are not provided.
            - If the question is from an OMR sheet, the **"colored" or "filled" bubble** is the student's selected answer. 
            - Infer the **correct answer** using your knowledge — do **not** rely on a provided answer key.
            - Student may answer just **2 a or 2 b instead of 2 a kunchenjunga or 2 b rain guage** in that case gemini should understand.
            - Compare the student's marked or selected option with your inferred correct option.
            - Award:
            - **Full marks** if the selected answer matches the inferred correct answer.
            - **Zero marks** if it does not.
            - There are **no partial marks** unless explicitly stated in the question.
            - Add student answer and gemini answer in feedback.
            - Ensure strict one-to-one matching between student option(get from the file it image) and correct answer(will not be provided so use model).
            - Use only **plain English** to explain why the score was given — no equations or formulas.
            - In the "Score Explanation" for an MCQ, simply state "Correct option selected" or "Incorrect option selected."
            - In the "Feedback" for an MCQ, if incorrect, you can suggest reviewing the concept related to the question.
            ---
            Even if we have sub sections name them question wise not like **Question 1 Section C:**
            Ok if we have sections in the question and answer simply put or ignore section
            Section {string or i}:
            Question {i}:
            Correct answer: {This is crucial}
            - Write **explanations** in plain text only; do not include **math, physics, or chemistry equations** inside text sentences.
            - Write **math, physics, and chemistry equations** separately in a different line using LaTeX format.
            - Use **double dollar signs only** to wrap all equations ($$...$$).
            - Do NOT use inline math or equations (for example, do not write $x^2$ inside a sentence).
            - Do NOT use \\[ \\] or \\( \\) or any other math or equation formatting.
            - Put each equation on its own line and keep it completely separate from text.
            - No equations or formulas in the same line          
            - Even if it is a numerical question or formula based question where one expects the formula to be part of the statement don't add in the same line
            Score: {actual score} / {total marks} this should be based on student answer not on the correct answer and .
            Score Explanation: {Clearly explain why the given score was awarded. If full marks are given, simply say: "All steps are correct and complete." If partial marks, explain which parts were missing or wrong. **Absolutely no mathematical symbols, equations, or LaTeX in this explanation. Describe everything in plain English.**}
            Feedback:
            Give clear, constructive feedback. Highlight strengths and areas of improvement. Keep it short and focused. **Do not use any mathematics, calculations, or LaTeX formulas here; explain everything in plain English.**
            Overall Areas of Improvement:
            Here add areas of improvements of all questions all in english no formulas. If had to add explain in english.
            Overall Achievements:
            Here add a combined achievement of all questions all in english no formulas. If had to add explain in english.
            input tokens: Number of input tokens send to gpt and images sent
            output tokes : Number of output tokens
            """

        if not content_data.get('image_buffers') and not content_data.get('text_content'):
            return "Error: No content (image or text) provided for AI analysis."

        try:
            messages = self._build_messages(system_prompt, content_data)
            
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=50000,
                # Optional: Add OpenRouter specific headers for site attribution
                # extra_headers={
                #     "HTTP-Referer": "<YOUR_SITE_URL>", # e.g., "https://www.example.com"
                #     "X-Title": "<YOUR_SITE_NAME>",     # e.g., "My Grading App"
                # },
                # extra_body={}, # Optional: For specific OpenRouter features, consult their docs
            )
            return completion.choices[0].message.content

        except Exception as e:
            print(f"OpenRouter API Error during single file analysis: {e}")
            return f"An unexpected error occurred during AI analysis: {e}"

    def analyze_Youtube_pair_ai(self, question_path, answer_path):
        """
        Analyzes separate question and answer documents (images and/or text)
        using the DeepSeek model via OpenRouter API.
        """
        system_prompt = """
            You are an AI assistant that evaluates student answers based on provided questions and answers.
            For each question, assign a score out of the total marks and provide detailed feedback.
            Return your response in **EXACTLY** the following format for each question:
            We may also get MCQ's, essay types and numerical questions so validate accordingly.
            We may also get OMR sheets with marked bubbles so compare question with colored answer properly.
            ---
            For **Multiple Choice Questions (MCQs)**:
            - See here only one file will be uploaded with question and student answer in the same.
            - **Caution** Student answer may be different answer from actual, as acutuals are not provided.
            - **Caution** models is for some reason making the correct anwert as student answer. student answer get from the image or file and correct answer using model or internet.

            - **Example:**
            Evaluate the following MCQ.
            Question: What is the powerhouse of the cell?
            Options:
            A. Nucleus  
            B. Mitochondria  
            C. Ribosome  
            D. Golgi apparatus
            gemini should get the correct answer then check with student answer which may be ticking or writing 2 b or 2b mitocondria.
            Do a proper reasoning give answers which have to be concise. Check with student selected answer.
            - Students may simply use a **tick** or **fill the OMR** or **underline it** that is the student answer select the option as student answer.
            - Correct answer get from the **model** as actuals are not provided.
            - If the question is from an OMR sheet, the **"colored" or "filled" bubble** is the student's selected answer. 
            - Infer the **correct answer** using your knowledge — do **not** rely on a provided answer key.
            - Student may answer just **2 a or 2 b instead of 2 a kunchenjunga or 2 b rain guage** in that case gemini should understand.
            - Compare the student's marked or selected option with your inferred correct option.
            - Award:
            - **Full marks** if the selected answer matches the inferred correct answer.
            - **Zero marks** if it does not.
            - There are **no partial marks** unless explicitly stated in the question.
            - Add student answer and gemini answer in feedback.
            - Ensure strict one-to-one matching between student option(get from the file it image) and correct answer(will not be provided so use model).
            - Use only **plain English** to explain why the score was given — no equations or formulas.
            - In the "Score Explanation" for an MCQ, simply state "Correct option selected" or "Incorrect option selected."
            - In the "Feedback" for an MCQ, if incorrect, you can suggest reviewing the concept related to the question.
            ---
            Even if we have sub sections name them question wise not like **Question 1 Section C:**
            Ok if we have sections in the question and answer simply put or ignore section
            Section {string or i}:
            Question {i}:
            Correct answer: {This is crucial}
            - Write **explanations** in plain text only; do not include **math, physics, or chemistry equations** inside text sentences.
            - Write **math, physics, and chemistry equations** separately in a different line using LaTeX format.
            - Use **double dollar signs only** to wrap all equations ($$...$$).
            - Do NOT use inline math or equations (for example, do not write $x^2$ inside a sentence).
            - Do NOT use \\[ \\] or \\( \\) or any other math or equation formatting.
            - Put each equation on its own line and keep it completely separate from text.
            - No equations or formulas in the same line          
            - Even if it is a numerical question or formula based question where one expects the formula to be part of the statement don't add in the same line
            Score: {actual score} / {total marks} this should be based on student answer not on the correct answer and .
            Score Explanation: {Clearly explain why the given score was awarded. If full marks are given, simply say: "All steps are correct and complete." If partial marks, explain which parts were missing or wrong. **Absolutely no mathematical symbols, equations, or LaTeX in this explanation. Describe everything in plain English.**}
            Feedback:
            Give clear, constructive feedback. Highlight strengths and areas of improvement. Keep it short and focused. **Do not use any mathematics, calculations, or LaTeX formulas here; explain everything in plain English.**
            Overall Areas of Improvement:
            Here add areas of improvements of all questions all in english no formulas. If had to add explain in english.
            Overall Achievements:
            Here add a combined achievement of all questions all in english no formulas. If had to add explain in english.
            input tokens: Number of input tokens send to gpt and images sent
            output tokes : Number of output tokens
            """
        
        # Combine question and answer content into a single structure
        combined_content = {
            'image_buffers': [],
            'text_content': ""
        }
        
        # Add question content
        if 'image_buffers' in question_path and question_path['image_buffers']:
            combined_content['image_buffers'].extend(question_path['image_buffers'])
        if 'text_content' in question_path and question_path['text_content']:
            combined_content['text_content'] += "--- QUESTION PAPER ---\n" + question_path['text_content'] + "\n\n"
        
        # Add answer content
        if 'image_buffers' in answer_path and answer_path['image_buffers']:
            combined_content['image_buffers'].extend(answer_path['image_buffers'])
        if 'text_content' in answer_path and answer_path['text_content']:
            combined_content['text_content'] += "--- STUDENT ANSWERS ---\n" + answer_path['text_content']

        if not combined_content.get('image_buffers') and not combined_content.get('text_content'):
            return "Error: No content provided for analysis."

        try:
            messages = self._build_messages(system_prompt, combined_content)
            
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=50000,
                # Optional: Add OpenRouter specific headers for site attribution
                # extra_headers={
                #     "HTTP-Referer": "<YOUR_SITE_URL>", # e.g., "https://www.example.com"
                #     "X-Title": "<YOUR_SITE_NAME>",     # e.g., "My Grading App"
                # },
                # extra_body={}, # Optional: For specific OpenRouter features, consult their docs
            )
            return completion.choices[0].message.content

        except Exception as e:
            print(f"OpenRouter API Error during question/answer pair analysis: {e}")
            return f"An unexpected error occurred during AI analysis: {e}"

# Example Usage (assuming you have .env configured and sample image/text data)
if __name__ == "__main__":
    # Ensure you have 'decouple' installed: pip install python-decouple
    # Ensure you have 'Pillow' installed: pip install Pillow
    # Ensure you have 'openai' installed: pip install openai

    # Create a dummy .env file for testing if you don't have one
    # with open('.env', 'w') as f:
    #     f.write('OPENROUTER_API_KEY="sk-YOUR_OPENROUTER_API_KEY_HERE"\n')
    #     # Replace "sk-YOUR_OPENROUTER_API_KEY_HERE" with your actual key

    helper = OpenAIHelper()

    # --- Example for analyze_qna_single_file_ai ---
    print("\n--- Testing analyze_qna_single_file_ai ---")
    dummy_text_content_single = "Question 1: What is the capital of France?\nStudent Answer: Paris\nQuestion 2: Who painted the Mona Lisa?\nStudent Answer: Leonardo da Vinci"
    
    # You would typically get image_buffers from file uploads
    # For a placeholder, let's assume no image for this example
    content_for_single_file = {
        'image_buffers': [], # List of BytesIO objects if images are present
        'text_content': dummy_text_content_single
    }
    
    # response_single = helper.analyze_qna_single_file_ai(content_for_single_file)
    # print(response_single)

    # Note: Running this will consume API tokens.
    # Uncomment the above two lines to actually make the API call.


    # --- Example for analyze_Youtube_pair_ai ---
    print("\n--- Testing analyze_Youtube_pair_ai ---")
    question_text = "Question: What is the largest planet in our solar system?\nOptions: A. Earth B. Jupiter C. Mars D. Venus"
    answer_text = "Student Answer: B. Jupiter"

    question_data = {
        'image_buffers': [],
        'text_content': question_text
    }
    answer_data = {
        'image_buffers': [],
        'text_content': answer_text
    }

    # response_pair = helper.analyze_Youtube_pair_ai(question_data, answer_data)
    # print(response_pair)

    # Note: Running this will consume API tokens.
    # Uncomment the above two lines to actually make the API call.

    print("\nRemember to replace placeholder API keys, site URL, and site name if you use extra_headers.")
    print("Also, provide actual image BytesIO objects for image analysis.")