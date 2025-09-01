import openai
import base64
from io import BytesIO
from decouple import config # Securely load API keys from .env file

class OpenAIHelper:
    def __init__(self):
        """Initialize OpenAI Client with API Key"""
        self.client = openai.Client(api_key=config("OPENAI_API_KEY"))

    def analyze_qna_single_file_ai(self, content_data):
        """
        Analyzes a question & answer sheet using OpenAI GPT-4o.
        Can accept a combination of image buffers and text content.
        
        Args:
            content_data (dict): A dictionary containing:
                'image_buffers' (list of BytesIO): List of image buffers (e.g., from PDF pages).
                'text_content' (str): Extracted text content from the document.
        """
        messages_content = []
        
        # System instruction for GPT
        #- Only one file will be uploaded with question and student answer in the same.
        #    - **Caution** Student answer may be different answer from actual, as acutuals are not provided.
        #    - **Caution** models is for some reason making the correct anwert as student answer. student answer get from the image or file and correct answer using model or internet.

        system_instruction_template = """
            You are an AI assistant that evaluates student answers based on provided questions and answers.
            For each question, assign a score out of the total marks and provide detailed feedback.
            Return your response in **EXACTLY** the following format for each question:
            We may also get MCQ's, essay types and numerical questions so validate accordingly.
            We may also get OMR sheets with marked bubbles so compare question with colored answer properly.
           ---
            For **Multiple Choice Questions (MCQs)**:
            For MCQs handle the question in a 2 step process :
            Step 1: Get the Correct Answer (without options) .This is the “answer key” to the question.
            You are a subject expert. Answer the following question **without any options**, and provide only the correct “answer key” in short form.
            
            - **Example:**
            What is the derivative of sin(x)?
            Expected Output as the “answer key” :
            The derivative of sin(x) is cos(x).
            Step 2: “Do not solve the question again. Just match the option selected by the student using the “answer key” from Step 1.  Match the “answer key” against the option selected by the student. 
            The student can select the option either by ticking the option or in writing by mentioning the option number or alphabet (lowercase or uppercase permitted) with or without the text detailed in the option as per the original MCQ question.
            Now you take that correct “answer key” - (cos(x) in this case), and programmatically compare it with the student’s selected option.
            Example MCQ options:
            Options:
            A. cos(x)  
            B. -cos(x)  
            C. -sin(x)  
            D. sin(x)  

            Correct Answer Text: cos(x)  
            Student selected: B. -cos(x)
            You then:
                1. Match cos(x) to A
                2. Evaluate: Did the student choose A?
            
            Award:
            - **Full marks** if the selected answer matches the inferred correct answer.
            - **Zero marks** if it does not match the correct answer.
            - **Zero marks** if there is no answer.
            - There are **no partial marks** unless explicitly stated in the question.
            Give a brief explanation of why the score was given.
            Feedback:
            - Add student answer and the model answer in feedback.
            - Use only **plain English** to explain why the score was given — no equations or formulas.
            - In the "Score Explanation" for an MCQ, simply state "Correct option selected" or "Incorrect option selected."
            - In the "Feedback" for an MCQ, if incorrect, you can suggest reviewing the concept related to the question.
            ---
            Even if we have sub sections name them question wise not like **Question 1 Section C:**
            Ok if we have sections in the question and answer simply put or ignore section
            Section {string or i}:
            Question {i}:
            Correct answer: {This is crucial}
            - Add the question text here from the image or pdf or doc.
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
        
        user_prompt_text_base = "Analyze the provided student answer sheet. Evaluate, score, and suggest improvements. Follow the format strictly."

        # Add image content if available
        if 'image_buffers' in content_data and content_data['image_buffers']:
            messages_content.append({"type": "text", "text": user_prompt_text_base})
            for i, img_buffer in enumerate(content_data['image_buffers']):
                img_buffer.seek(0) # Ensure buffer is at the beginning
                base64_image = base64.b64encode(img_buffer.read()).decode("utf-8")
                messages_content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_image}"}})
                if i == 0: # Add specific instruction for images if it's the first page
                    messages_content.append({"type": "text", "text": "The following images represent the pages of the answer sheet."})
        
        # Add text content if available (after images for context)
        if 'text_content' in content_data and content_data['text_content']:
            if not messages_content: # If no images were added, start with the user prompt
                messages_content.append({"type": "text", "text": user_prompt_text_base})
            # Add the text content itself as a separate message, providing context
            messages_content.append({"type": "text", "text": "Additionally, here is the extracted text content from the document for detailed textual analysis:\n" + content_data['text_content']})
        
        if not messages_content:
            return "Error: No content (image or text) provided for AI analysis."

        try:
            # API request to analyze the content
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_instruction_template},
                    {"role": "user", "content": messages_content}
                ],
                max_tokens=5000
            )

            return response.choices[0].message.content

        except openai.APIError as e:
            print(f"OpenAI API Error: {e}")
            return f"Error from OpenAI API: {e}"
        except Exception as e:
            return f"An unexpected error occurred during AI analysis: {e}"
        
    def analyze_question_answer_pair_ai(self, question_path, answer_path):
        """
        Analyzes a question paper and an answer sheet using OpenAI GPT-4o.
        This function expects separate inputs for the question paper and the answer sheet.
        
        Args:
            question_content_data (dict): A dictionary containing:
                'image_buffers' (list of BytesIO): List of image buffers for question paper pages.
                'text_content' (str): Extracted text content from the question paper.
            answer_content_data (dict): A dictionary containing:
                'image_buffers' (list of BytesIO): List of image buffers for answer sheet pages.
                'text_content' (str): Extracted text content from the answer sheet.
        """
        messages_content = []
        
        # System instruction for GPT - This defines the format of GPT's output
        # Don't touch it from Question{i} to Overall Achievements: as it is crucial for the output format
        system_instruction_template = """
            You are an AI assistant that evaluates student answers based on provided questions and answers.
            For each question, assign a score out of the total marks and provide detailed feedback.
            Return your response in **EXACTLY** the following format for each question:
            We may also get MCQ's, essay types and numerical questions so validate accordingly.
            We may also get OMR sheets with marked bubbles so compare question with colored answer properly.
           ---
            For **Multiple Choice Questions (MCQs)**:
            For MCQs handle the question in a 2 step process :
            Step 1: Get the Correct Answer (without options) .This is the “answer key” to the question.
            You are a subject expert. Answer the following question **without any options**, and provide only the correct “answer key” in short form.
            
            - **Example:**
            What is the derivative of sin(x)?
            Expected Output as the “answer key” :
            The derivative of sin(x) is cos(x).
            Step 2: “Do not solve the question again. Just match the option selected by the student using the “answer key” from Step 1.  Match the “answer key” against the option selected by the student. 
            The student can select the option either by ticking the option or in writing by mentioning the option number or alphabet (lowercase or uppercase permitted) with or without the text detailed in the option as per the original MCQ question.
            Now you take that correct “answer key” - (cos(x) in this case), and programmatically compare it with the student’s selected option.
            Example MCQ options:
            Options:
            A. cos(x)  
            B. -cos(x)  
            C. -sin(x)  
            D. sin(x)  

            Correct Answer Text: cos(x)  
            Student selected: B. -cos(x)
            You then:
                1. Match cos(x) to A
                2. Evaluate: Did the student choose A?
            
            Award:
            - **Full marks** if the selected answer matches the inferred correct answer.
            - **Zero marks** if it does not match the correct answer.
            - **Zero marks** if there is no answer.
            - There are **no partial marks** unless explicitly stated in the question.
            Give a brief explanation of why the score was given.
            Feedback:
            - Add student answer and the model answer in feedback.
            - Use only **plain English** to explain why the score was given — no equations or formulas.
            - In the "Score Explanation" for an MCQ, simply state "Correct option selected" or "Incorrect option selected."
            - In the "Feedback" for an MCQ, if incorrect, you can suggest reviewing the concept related to the question.
            ---
            Even if we have sub sections name them question wise not like **Question 1 Section C:**
            Ok if we have sections in the question and answer simply put or ignore section
            Section {string or i}:
            Question {i}:
            Correct answer: {This is crucial}
            - Add the question text here from the image or pdf or doc.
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
        
        # Initial user instruction to set the context for GPT
        messages_content.append({"type": "text", "text": "I am providing a question paper and a student's answer sheet. Please evaluate the student's answers against the questions. Follow the specified output format strictly."})

        # --- Add Question Paper Content ---
        messages_content.append({"type": "text", "text": "\n--- Question Paper Content ---"})
        if 'image_buffers' in question_path and question_path['image_buffers']:
            messages_content.append({"type": "text", "text": "Visual pages of the question paper:"})
            for img_buffer in question_path['image_buffers']:
                img_buffer.seek(0) # Ensure buffer is at the beginning
                base64_image = base64.b64encode(img_buffer.read()).decode("utf-8")
                messages_content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_image}"}})
        
        if 'text_content' in question_path and question_path['text_content']:
            messages_content.append({"type": "text", "text": "Extracted text from the question paper (for detailed textual understanding):\n" + question_path['text_content']})

        # --- Add Answer Sheet Content ---
        messages_content.append({"type": "text", "text": "\n--- Student Answer Sheet Content ---"})
        if 'image_buffers' in answer_path and answer_path['image_buffers']:
            messages_content.append({"type": "text", "text": "Visual pages of the student's answer sheet:"})
            for img_buffer in answer_path['image_buffers']:
                img_buffer.seek(0) # Ensure buffer is at the beginning
                base64_image = base64.b64encode(img_buffer.read()).decode("utf-8")
                messages_content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_image}"}})
        
        if 'text_content' in answer_path and answer_path['text_content']:
            messages_content.append({"type": "text", "text": "Extracted text from the student's answer sheet (for detailed textual analysis):\n" + answer_path['text_content']})
        
        # Final instruction for AI
        messages_content.append({"type": "text", "text": "\nNow, based on the question paper and the student's answers provided above, evaluate each question and generate the complete evaluation report following the format specified in the system instructions. Focus on accuracy, completeness, and clarity in the correct answers, score explanations, feedback, and overall summaries."})

        if not messages_content:
            return "Error: No content (image or text) provided for AI analysis."

        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_instruction_template},
                    {"role": "user", "content": messages_content}
                ],
                max_tokens=5000 # Increased max_tokens as we're sending more content
            )
            print("Response from OpenAI (Question/Answer Pair Analysis):\n", response.choices[0].message.content)
            return response.choices[0].message.content

        except openai.APIError as e:
            print(f"OpenAI API Error: {e}")
            return f"Error from OpenAI API: {e}"
        except Exception as e:
            print(f"An unexpected error occurred during AI analysis: {e}")
            return f"An unexpected error occurred during AI analysis: {e}"
