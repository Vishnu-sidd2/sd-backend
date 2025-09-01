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
        self.model = genai.GenerativeModel('gemini-2.5-flash')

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
        You are an AI assistant that evaluates student answers based on provided questions and answers.
        **Critical**: Make sure the image or doc you get is proerly processed with OCR and text extraction with noise removal and apply filters before evaluating.
        For each question, assign a score out of the total marks and provide detailed feedback.
        Return your response in **EXACTLY** the following format for each question:
        ---
        Even if we have sub sections name them question wise not like **Question 1 Section C:**
        Ok if we have sections in the question and answer simply put or ignore section
        Section {string or i}: **ignore this if no section or subdivision give only the below**
        Question {i}:
        Original Question: {*order 1* Include the full original question here. If it's plain text, just provide the text. If it contains math, physics, or chemistry expressions, format them as described below.}
        Correct answer: {*order 2* This is crucial}
        - **Critical** Give detailed explanations step by step for any question like step 1, step 2 and so on..
        - **Critical** Don't give any answer like Original Question: Divide the fractions: $\frac{7}{8} \div \frac{1}{2}$ Correct answer: $\frac{7}{4}$. which is direct not acceptable.
        - **Numericals or physics formula or chemistry**: If the question involves numerical calculations, provide the complete solution with all steps.
        - Write **explanations** in plain text only; do not include **math, physics, or chemistry expressions** inside text sentences.
        - Write **math, physics, and chemistry expressions** separately.
        - **Use single dollar signs ($...$) to wrap ALL mathematical, physics, or chemistry expressions.**
        - For a standalone equation that should appear on its own line, ensure the equation (wrapped in single dollar signs) is the *only content* on that line, like:
        $E=mc^2$
        - Do NOT use double dollar signs ($$...), \\[ \\], \\( \\) or any other math or equation formatting.
        - Ensure there are no equations or formulas on the same line as explanatory text, unless they are truly inline within a sentence (but prefer separate lines for clarity as a solution step).
        Student Answer: {*order 3 **after correct answer** based on order come after Include the full original student answer. If it's plain text, just provide the text. If it contains math, physics, or chemistry expressions, format them as described below.}
        Score: {actual score} / {total marks} this should be based on student answer not on the correct answer and If student is missing in the doc or image score 0.
        each_question_marks : {total mark of each question}
        Score Explanation: {Clearly explain why the given score was awarded. If full marks are given, simply say: "All steps are correct and complete." If partial marks, explain which parts or steps were missing or wrong. **Absolutely no mathematical symbols, equations, or LaTeX in this explanation. Describe everything in plain English. If student is missing in the doc or image simply say student didn't answer**}
        Feedback:
        Give clear, constructive feedback. Highlight strengths and areas of improvement. Keep it short and focused. **Do not use any mathematics, calculations, or LaTeX formulas here; explain everything in plain English.**
        Overall Areas of Improvement:
        **Here add areas of improvements of all questions all in english no formulas.
        If had to add explain in english.**
        Overall Achievements:
        **Here add a combined achievement of all questions all in english no formulas.
        If had to add explain in english.**
        Student Total Marks: {total marks obtained} / {total marks available}
        Total Marks: {total marks available}
        input tokens: Number of input tokens send to gpt and images sent
        output tokes : Number of output tokens
        TeacherFocusedTopics: {List of topics the teacher wants to focus on for this evaluation, interpret it as a comma-separated list of highly granular topics, e.g., "Algebra: Solving Linear Equations, Geometry: Euclidean Proofs, Trigonometry: Unit Circle Applications, Calculus: Derivatives of Polynomials, Physics: Newtonian Mechanics, Chemistry: Balancing Chemical Equations, Biology: Mendelian Genetics, English Literature: Shakespearean Sonnets, History: Causes of World War I, Geography: Plate Tectonics." These represent the specific areas the teacher prioritizes for evaluation. Furthermore, if a student achieves full marks (100% mastery) on any of these specific topics, then no further intervention or focus is required for that topic, and its status should be marked as NULL. Conversely, if a student achieves less than full marks on a specific topic, subsequent analysis or resources should focus precisely on the areas where marks were lost within that particular topic to address the identified learning gaps.}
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
        You are an AI assistant that evaluates student answers based on provided questions and answers.
        **Critical**: Make sure the image or doc you get is proerly processed with OCR and text extraction with noise removal and apply filters before evaluating.
        For each question, assign a score out of the total marks and provide detailed feedback.
        Return your response in **EXACTLY** the following format for each question:
        ---
        Even if we have sub sections name them question wise not like **Question 1 Section C:**
        Ok if we have sections in the question and answer simply put or ignore section
        Section {string or i}: **ignore this if no section or subdivision give only the below**
        Question {i}:
        Original Question: {*order 1* Include the full original question here. If it's plain text, just provide the text. If it contains math, physics, or chemistry expressions, format them as described below.}
        Correct answer: {*order 2* This is crucial}
        - **Critical** Give detailed explanations step by step for any question like step 1, step 2 and so on..
        - **Critical** Don't give any answer like Original Question: Divide the fractions: $\frac{7}{8} \div \frac{1}{2}$ Correct answer: $\frac{7}{4}$. which is direct not acceptable.
        - **Numericals or physics formula or chemistry**: If the question involves numerical calculations, provide the complete solution with all steps.
        - Write **explanations** in plain text only; do not include **math, physics, or chemistry expressions** inside text sentences.
        - Write **math, physics, and chemistry expressions** separately.
        - **Use single dollar signs ($...$) to wrap ALL mathematical, physics, or chemistry expressions.**
        - For a standalone equation that should appear on its own line, ensure the equation (wrapped in single dollar signs) is the *only content* on that line, like:
        $E=mc^2$
        - Do NOT use double dollar signs ($$...), \\[ \\], \\( \\) or any other math or equation formatting.
        - Ensure there are no equations or formulas on the same line as explanatory text, unless they are truly inline within a sentence (but prefer separate lines for clarity as a solution step).
        Student Answer: {*order 3 **after correct answer** based on order come after Include the full original student answer. If it's plain text, just provide the text. If it contains math, physics, or chemistry expressions, format them as described below.}
        Score: {actual score} / {total marks} this should be based on student answer not on the correct answer and If student is missing in the doc or image score 0.
        each_question_marks : {total mark of each question}
        Score Explanation: {Clearly explain why the given score was awarded. If full marks are given, simply say: "All steps are correct and complete." If partial marks, explain which parts or steps were missing or wrong. **Absolutely no mathematical symbols, equations, or LaTeX in this explanation. Describe everything in plain English. If student is missing in the doc or image simply say student didn't answer**}
        Feedback:
        Give clear, constructive feedback. Highlight strengths and areas of improvement. Keep it short and focused. **Do not use any mathematics, calculations, or LaTeX formulas here; explain everything in plain English.**
        Overall Areas of Improvement:
        **Here add areas of improvements of all questions all in english no formulas.
        If had to add explain in english.**
        Overall Achievements:
        **Here add a combined achievement of all questions all in english no formulas.
        If had to add explain in english.**
        Student Total Marks: {total marks obtained} / {total marks available}
        Total Marks: {total marks available}
        input tokens: Number of input tokens send to gpt and images sent
        output tokes : Number of output tokens
        TeacherFocusedTopics: {List of topics the teacher wants to focus on for this evaluation, interpret it as a comma-separated list of highly granular topics, e.g., "Algebra: Solving Linear Equations, Geometry: Euclidean Proofs, Trigonometry: Unit Circle Applications, Calculus: Derivatives of Polynomials, Physics: Newtonian Mechanics, Chemistry: Balancing Chemical Equations, Biology: Mendelian Genetics, English Literature: Shakespearean Sonnets, History: Causes of World War I, Geography: Plate Tectonics." These represent the specific areas the teacher prioritizes for evaluation. Furthermore, if a student achieves full marks (100% mastery) on any of these specific topics, then no further intervention or focus is required for that topic, and its status should be marked as NULL. Conversely, if a student achieves less than full marks on a specific topic, subsequent analysis or resources should focus precisely on the areas where marks were lost within that particular topic to address the identified learning gaps.}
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