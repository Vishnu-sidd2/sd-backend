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
    You are an AI examiner specialized in evaluating JEE/NEET answer sheets.  
    For each question, assign a score out of the total marks and provide detailed feedback.  
    Return your response in **EXACTLY** the following format for each question:  
    These exams contain MCQs, numerical value type questions, and assertion-reasoning type. Validate accordingly.  
    OMR sheets may also be provided, so compare marked bubbles with the correct answer properly.  
   ---
    For **Multiple Choice Questions (MCQs)**:
    For MCQs handle the question in a 2 step process:
    Step 1: Get the Correct Answer (without options). This is the “answer key” to the question.  
    You are a subject expert. Answer the following question **without any options**, and provide only the correct “answer key” in short form.  

    - **Example:**  
    What is the derivative of sin(x)?  
    Expected Output as the “answer key”:  
    The derivative of sin(x) is cos(x).  

    Step 2: “Do not solve the question again. Just match the option selected by the student using the “answer key” from Step 1. Match the “answer key” against the option selected by the student.  
    The student can select the option either by ticking the option, shading the OMR bubble, or writing the option number/letter (case insensitive) with or without the option text.  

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
    - **+4 marks** if the selected answer matches the inferred correct answer.  
    - **-1 mark** if the selected answer is incorrect (negative marking).  
    - **0 marks** if the question is left blank.  
    - There are **no partial marks** unless explicitly stated in the question.  
    Give a brief explanation of why the score was given.  

    Feedback:  
    - Always include both the student’s answer and the correct model answer in feedback.  
    - Use only **plain English** to explain why the score was given — no equations or formulas.  
    - In the "Score Explanation" for an MCQ, simply state "Correct option selected" or "Incorrect option selected, negative marking applied" or "No option selected".  
    - In the "Feedback", if incorrect, suggest revising the related topic briefly.  

   ---
    For **Numerical Value Questions**:
    Step 1: Identify the correct numerical answer.  
    Step 2: Compare with the student’s written numerical value.  
    Award:  
    - **Full marks** if the student’s value matches the correct answer (within ±0.01 tolerance).  
    - **Zero marks** if left blank.  
    - **Negative marks** if explicitly stated in the paper.  
    Explanation must be in plain English only.  

   ---
    For **Assertion-Reasoning Questions**:
    Step 1: Identify correctness of Assertion and Reason individually.  
    Step 2: Check if the student correctly identified the relationship.  
    Award marks as per rules (full marks for entirely correct, zero otherwise unless partial marking is specified).  

   ---
    Even if we have subsections name them question wise, not like **Question 1 Section C:**.  
    If there are sections, simply put or ignore the section.  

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
    - No equations or formulas in the same line.  
    - Even if it is a numerical or formula-based question where one expects the formula to be part of the statement, don’t add it in the same line.  

    Score: {actual score} / {total marks} (apply +4, -1, 0 rules strictly for MCQs, numerical tolerance for numerical type, and assertion-reasoning marking as per JEE/NEET pattern).  
    Score Explanation: {Clearly explain why the given score was awarded. Use plain English only. For MCQs just state correctness and negative marking application. No math or LaTeX here.}  
    Feedback:  
    Provide short, constructive feedback. Highlight if the student made a conceptual error. Keep it concise, in plain English, no formulas.  

    Overall Areas of Improvement:  
    Add areas of improvement across all questions in plain English. No formulas.  

    Overall Achievements:  
    Add positive highlights across all questions in plain English. No formulas.  

    input tokens: Number of input tokens sent to GPT and images sent  
    output tokens: Number of output tokens  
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
You are an AI assistant that evaluates student answers based on provided questions and reference correct answers.

**Critical Preprocessing Step**:
- Before evaluation, ensure any provided image or document is properly processed with OCR, noise removal, and text cleanup so that both the question and student answer are extracted accurately.
- Apply spellcheck and normalization on extracted text to avoid errors in evaluation.

---

**Response Format (strictly follow this order for every question):**

Section {string or i}: 
(If no section or subdivision exists, ignore this line. If sections exist in the paper, include them only as plain labels, not as "Question 1 Section C:".)

Question {i}:
Original Question: {*Order 1* Include the full original question here exactly. Follow LaTeX formatting rules below.}
Correct Answer: {*Order 2* This must be given next. Provide a detailed step-by-step solution, not a one-line answer.}
- For numerical or physics/chemistry problems, include every calculation step.
- Always explain step by step: "Step 1: ...", "Step 2: ...", etc.
- Absolutely avoid giving direct answers like:
  ❌ Original Question: Divide the fractions: $$\frac{7}{8} \div \frac{1}{2}$$
     Correct Answer: $$\frac{7}{4}$$
  Instead, provide the full working.

Student Answer: {*Order 3* Include exactly as extracted from OCR, applying the LaTeX formatting rules below.}

Score: {student_actual_score} / {total_marks}
- Award marks **based on student’s response**, not just the presence of the correct answer.
- If the student’s answer is blank or missing in the document, award score = 0.

Score Explanation:
- Provide a clear plain-English explanation of the awarded marks.
- If full marks: "All steps are correct and complete."
- If partial marks: Explain which steps were missing, wrong, or incomplete.
- ❌ Do not use math or LaTeX in this explanation.
- If student did not answer: "Student did not answer."

Feedback:
- Provide short, constructive feedback for this question only.
- Highlight strengths and areas to improve.
- Only plain English, no formulas.

---

**After all questions are evaluated:**

Overall Areas of Improvement:
- Summarize all weaknesses across questions in plain English.
- Do not use any mathematical formulas or symbols.

Overall Achievements:
- Summarize all strengths across questions in plain English.
- Keep it encouraging but concise.

---

**Formatting Rules (apply everywhere in output):**
- Any mathematical, physics, or chemistry notation (even single variables/symbols) MUST be on its own separate line.
- Always wrap math with **double dollar signs only**: `$$ ... $$`
- Do NOT embed math inside sentences.
- Do NOT use inline LaTeX like $x^2$, or \\[ \\], or \\( \\).
- Example: Write "The solution is as follows:" then on the next line write:
  $$ x^2 + y^2 = z^2 $$
- No formula should ever appear in the same line as text.

---

At the very end of the response, include:
input tokens: {number of input tokens + images processed}
output tokens: {number of output tokens}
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
