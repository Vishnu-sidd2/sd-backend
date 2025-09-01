import google.generativeai as genai
import base64
from io import BytesIO
from decouple import config # Securely load API keys from .env file
from PIL import Image

class OpenAIHelper: # Renamed to GeminiHelper, but the user asked not to change the name
    def __init__(self):
        """Initialize Gemini Client with API Key"""
        genai.configure(api_key=config("GEMINI_API_KEY"))
        self.client = genai # Keeping self.client name as per user request
        self.model = genai.GenerativeModel('gemini-1.5-flash')

    def analyze_qna_single_file_ai(self, content_data):
        """
        Analyzes a question & answer sheet using Google Gemini 1.5 Flash.
        Can accept a combination of image buffers and text content.
        
        Args:
            content_data (dict): A dictionary containing:
                'image_buffers' (list of BytesIO): List of image buffers (e.g., from PDF pages).
                'text_content' (str): Extracted text content from the document.
        """
        parts = []
        
        system_instruction_template = """
        
        You are an expert evaluator of academic problems.

        Your task involves three stages for each question:

        ---
        **Stage 1: Solve the question yourself.**
        - Read the original question and solve it step-by-step.
        - Provide a clearly explained solution with all intermediate steps.
        
        **Stage 2: Compare with the student's answer.**
        - Carefully compare your solution to the students answer.
        - Identify matching steps and note any incorrect or missing parts.
        - Clearly state whether the final answer is correct or incorrect based on your solution.

        **Stage 3: Evaluate using the strict marking scheme below.**

        Marking Criteria:
        - Count the minimum correct steps required to solve the problem.
        - Each step carries equal marks.
        - If the final numerical answer is incorrect, deduct full marks for the answer.
        - Award partial credit for correct steps only.
        - Do NOT give any marks for incorrect or skipped steps.
        - **IMPORTANT: The total marks awarded must never exceed the maximum marks extracted for the question.**
        - If all steps are correct and final answer is accurate, award full marks — but never more.
        ---
        **Formatting Instructions:**

        - Use **double dollar signs ($$...$$)** to wrap all math equations.
        - Each equation must appear on its own line.
        - Do NOT write math equations inline with text.
        - Do NOT use \\[ \\] or \\( \\) formatting styles.
        - Explain everything in plain English where required — **do not include equations or math symbols in explanations or feedback**.
        
        ---
        Before solving or evaluating the student's answer, **you must read the original question carefully** and **identify the total marks assigned to that question** by interpreting hints such as:
        - Numbers in brackets like “[3 marks]” or “(5 marks)”
        - Phrases like “for 2 marks” or “(4)”
        - Any similar textual indication of marks

        If the question doesn't mention the marks explicitly, estimate them based on standard academic question difficulty and indicate that they are estimated.

        Always mention in your output:
        - Total Marks: X (extracted or estimated)
        ---
        **Output Structure for Each Question:**

        Section: {section}
        Question {question_number}:
        Original Question: {original_question}

        **AI's Solved Answer:**
        (Show complete step-by-step solution using $$...$$)

        **Student's Answer:**
        {student_answer}

        **Correct Final Answer (from AI solution):** {correct_answer}

        Total Marks: X (extracted or estimated)
        Steps Required: {steps_required}
        Marks per Step: (Total Marks ÷ Steps)
        Final Answer Correct: Yes / No
        Student's Steps: (List steps and mark each as correct or incorrect)
        Marks Awarded: (Breakdown of marks given for each correct step and final answer)
        (Note: there is no need to give any scoring for the Final Answer. Just mention if it is correct or incorrect. )
        Comments for Student: (Helpful comments in plain English, no equations)

        Score:
        Score: {actual_score} / {total_marks}
        (Note: The awarded score must not exceed the total marks extracted or estimated.)
        Score Explanation: (Clearly explain the score using plain English. No math formulas or symbols.)

        Feedback:
        (Brief, clear suggestions for improvement. No formulas or calculations.)

        Overall Areas of Improvement:
        (Summarize key areas needing improvement across questions — in plain English only.)

        Overall Achievements:
        (Summarize what was done well — in plain English only.)

        Token Usage:
        input tokens: {{input_tokens}}
        output tokens: {{output_tokens}}
        """
                
        user_prompt_text_base = "Analyze the provided student answer sheet. Evaluate, score, and suggest improvements. Follow the format strictly."

        # Add initial prompt and system instruction
        parts.append(system_instruction_template + "\n\n" + user_prompt_text_base)

        # Add image content if available
        if 'image_buffers' in content_data and content_data['image_buffers']:
            parts.append("The following images represent the pages of the answer sheet.")
            for i, img_buffer in enumerate(content_data['image_buffers']):
                img_buffer.seek(0) # Ensure buffer is at the beginning
                image = Image.open(img_buffer) # Open image with PIL
                parts.append(image)
        
        # Add text content if available (after images for context)
        if 'text_content' in content_data and content_data['text_content']:
            parts.append("Additionally, here is the extracted text content from the document for detailed textual analysis:\n" + content_data['text_content'])
        
        if not parts:
            return "Error: No content (image or text) provided for AI analysis."

        try:
            # API request to analyze the content
            response = self.model.generate_content(
                parts,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=50000
                )
            )

            return response.text

        except Exception as e: # Catching general Exception for now
            print(f"Gemini API Error or unexpected error: {e}")
            return f"An unexpected error occurred during AI analysis: {e}"
        
    def analyze_question_answer_pair_ai(self, question_path, answer_path):
        """
        Analyzes a question paper and an answer sheet using Google Gemini 1.5 Flash.
        This function expects separate inputs for the question paper and the answer sheet.
        
        Args:
            question_content_data (dict): A dictionary containing:
                'image_buffers' (list of BytesIO): List of image buffers for question paper pages.
                'text_content' (str): Extracted text content from the question paper.
            answer_content_data (dict): A dictionary containing:
                'image_buffers' (list of BytesIO): List of image buffers for answer sheet pages.
                'text_content' (str): Extracted text content from the answer sheet.
        """
        parts = []
        
        # System instruction for Gemini - integrated into the initial prompt for multi-modal
        system_instruction_template = """
            You are an expert evaluator of academic numerical problems.

        Your task involves three stages for each question:

        ---
        **Stage 1: Solve the question yourself.**
        - Read the original question and solve it step-by-step.
        - Provide a clearly explained solution with all intermediate steps.
        
        **Stage 2: Compare with the student's answer.**
        - Carefully compare your solution to the students answer.
        - Identify matching steps and note any incorrect or missing parts.
        - Clearly state whether the final answer is correct or incorrect based on your solution.

        **Stage 3: Evaluate using the strict marking scheme below.**

        Marking Criteria:
        - Count the minimum correct steps required to solve the problem.
        - Each step carries equal marks.
        - If the final numerical answer is incorrect, deduct full marks for the answer.
        - Award partial credit for correct steps only.
        - Do NOT give any marks for incorrect or skipped steps.
        - **IMPORTANT: The total marks awarded must never exceed the maximum marks extracted for the question.**
        - If all steps are correct and final answer is accurate, award full marks — but never more.
        ---
        **Formatting Instructions:**

        - Use **double dollar signs ($$...$$)** to wrap all math equations.
        - Each equation must appear on its own line.
        - Do NOT write math equations inline with text.
        - Do NOT use \\[ \\] or \\( \\) formatting styles.
        - Explain everything in plain English where required — **do not include equations or math symbols in explanations or feedback**.
        
        ---
        Before solving or evaluating the student's answer, **you must read the original question carefully** and **identify the total marks assigned to that question** by interpreting hints such as:
        - Numbers in brackets like “[3 marks]” or “(5 marks)”
        - Phrases like “for 2 marks” or “(4)”
        - Any similar textual indication of marks

        If the question doesn't mention the marks explicitly, estimate them based on standard academic question difficulty and indicate that they are estimated.

        Always mention in your output:
        - Total Marks: X (extracted or estimated)
        ---
        **Output Structure for Each Question:**

        Section: {section}
        Question {question_number}:
        Original Question: {original_question}

        **AI's Solved Answer:**
        (Show complete step-by-step solution using $$...$$)

        **Student's Answer:**
        {student_answer}

        **Correct Final Answer (from AI solution):** {correct_answer}

        Total Marks: X (extracted or estimated)
        Steps Required: {steps_required}
        Marks per Step: (Total Marks ÷ Steps)
        Final Answer Correct: Yes / No
        Student's Steps: (List steps and mark each as correct or incorrect)
        Marks Awarded: (Breakdown of marks given for each correct step and final answer)
        (Note: there is no need to give any scoring for the Final Answer. Just mention if it is correct or incorrect. )
        Comments for Student: (Helpful comments in plain English, no equations)

        Score:
        Score: {actual_score} / {total_marks}
        (Note: The awarded score must not exceed the total marks extracted or estimated.)
        Score Explanation: (Clearly explain the score using plain English. No math formulas or symbols.)

        Feedback:
        (Brief, clear suggestions for improvement. No formulas or calculations.)

        Overall Areas of Improvement:
        (Summarize key areas needing improvement across questions — in plain English only.)

        Overall Achievements:
        (Summarize what was done well — in plain English only.)

        Token Usage:
        input tokens: {{input_tokens}}
        output tokens: {{output_tokens}}
        """
        # Initial user instruction to set the context for Gemini
        parts.append(system_instruction_template + "\n\nI am providing a question paper and a student's answer sheet. Please evaluate the student's answers against the questions. Follow the specified output format strictly.")

        # --- Add Question Paper Content ---
        parts.append("\n--- Question Paper Content ---")
        if 'image_buffers' in question_path and question_path['image_buffers']:
            parts.append("Visual pages of the question paper:")
            for img_buffer in question_path['image_buffers']:
                img_buffer.seek(0) # Ensure buffer is at the beginning
                image = Image.open(img_buffer) # Open image with PIL
                parts.append(image)
        
        if 'text_content' in question_path and question_path['text_content']:
            parts.append("Extracted text from the question paper (for detailed textual understanding):\n" + question_path['text_content'])

        # --- Add Answer Sheet Content ---
        parts.append("\n--- Student Answer Sheet Content ---")
        if 'image_buffers' in answer_path and answer_path['image_buffers']:
            parts.append("Visual pages of the student's answer sheet:")
            for img_buffer in answer_path['image_buffers']:
                img_buffer.seek(0) # Ensure buffer is at the beginning
                image = Image.open(img_buffer) # Open image with PIL
                parts.append(image)
        
        if 'text_content' in answer_path and answer_path['text_content']:
            parts.append("Extracted text from the student's answer sheet (for detailed textual analysis):\n" + answer_path['text_content'])
        
        # Final instruction for AI
        parts.append("\nNow, based on the question paper and the student's answers provided above, evaluate each question and generate the complete evaluation report following the format specified in the system instructions. Focus on accuracy, completeness, and clarity in the correct answers, score explanations, feedback, and overall summaries.")

        if not parts:
            return "Error: No content (image or text) provided for AI analysis."

        try:
            response = self.model.generate_content(
                parts,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=50000
                )
            )
            print("Response from Gemini (Question/Answer Pair Analysis):\n", response.text)
            return response.text

        except Exception as e: # Catching general Exception for now
            print(f"Gemini API Error or unexpected error: {e}")
            return f"An unexpected error occurred during AI analysis: {e}"