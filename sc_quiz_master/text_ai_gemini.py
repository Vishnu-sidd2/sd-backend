import os
import google.generativeai as genai
from dotenv import load_dotenv
import re
import tempfile
import subprocess
from io import BytesIO
from PIL import Image
import shutil
import time
import tempfile

class OpenAIHelper:
    def __init__(self):
        load_dotenv()
        api_key = os.getenv('GEMINI_API_KEY')
        if not api_key:
            raise ValueError("GEMINI_API_KEY not found in environment variables")
            
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-1.5-flash')
        self.latex_available = self._check_latex_availability()
        
    def _check_latex_availability(self):
        """Check if LaTeX compiler is available on the system."""
        # Try the specific installation path first
        custom_path = r'C:\Users\vishn\AppData\Local\Programs\MiKTeX\miktex\bin\x64\pdflatex.exe'
        
        # Check the custom path first
        if os.path.exists(custom_path):
            try:
                result = subprocess.run(
                    [custom_path, '--version'],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=subprocess.CREATE_NO_WINDOW
                )
                if result.returncode == 0:
                    print(f"Found pdflatex at: {custom_path}")
                    return True
            except Exception as e:
                print(f"Error running pdflatex from custom path: {e}")
        
        # Fall back to checking PATH
        try:
            result = subprocess.run(
                ['pdflatex', '--version'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            if result.returncode == 0:
                print("Found pdflatex in PATH")
                return True
        except Exception as e:
            print(f"pdflatex not found in PATH: {e}")
            
        print("\npdfLaTeX not found. Please ensure MiKTeX is properly installed and in your system PATH.")
        print(f"Tried path: {custom_path}")
        print("\nTo add MiKTeX to PATH:")
        print("1. Open Windows Settings")
        print("2. Search for 'Environment Variables'")
        print("3. Edit 'Path' under 'System variables'")
        print("4. Add: C:\\Users\\vishn\\AppData\\Local\\Programs\\MiKTeX\\miktex\\bin\\x64\\")
        return False
    
    def _clean_latex_code(self, latex_code: str) -> str:
        """Remove markdown fences (```latex ... ```) from LLM output."""
        cleaned = latex_code.strip()
        # Remove ```latex or ```tex
        cleaned = re.sub(r"^```[a-zA-Z]*\n", "", cleaned)
        # Remove trailing ```
        cleaned = re.sub(r"\n```$", "", cleaned)
        return cleaned.strip()
    
    
    def compile_latex_to_image(self, latex_code, debug: bool = False):
        """
        Compile LaTeX/TikZ to PNG bytes.
        If debug=True the temp folder is kept and its path is printed for inspection.
        Returns: bytes (PNG) or None on failure.
        """
        import time
        temp_dir = tempfile.mkdtemp()
        try:
            # Prepare LaTeX document
            if r"\documentclass" in latex_code:
                tex_content = latex_code
            else:
                tex_content = (
                    r'\documentclass[border=1pt]{standalone}' + '\n'
                    r'\usepackage{tikz}' + '\n'
                    r'\usepackage{amsmath}' + '\n'
                    r'\usepackage{amssymb}' + '\n'
                    r'\begin{document}' + '\n'
                    f'{latex_code}\n'
                    r'\end{document}'
                )

            tex_path = os.path.join(temp_dir, 'diagram.tex')
            with open(tex_path, 'w', encoding='utf-8') as f:
                f.write(tex_content)

            # Locate pdflatex
            pdflatex_path = shutil.which('pdflatex')
            if not pdflatex_path:
                pdflatex_path = r"C:\Users\vishn\AppData\Local\Programs\MiKTeX\miktex\bin\x64\pdflatex.exe"
            
            if not os.path.exists(pdflatex_path):
                print("pdflatex not found at hardcoded path and not on PATH.")
                if debug:
                    print("Temp dir preserved at:", temp_dir)
                return None

            # Run pdflatex twice (helps with TikZ / refs)
            proc = None
            for i in range(2):
                proc = subprocess.run(
                    [pdflatex_path, '-interaction=nonstopmode', '-halt-on-error', 'diagram.tex'],
                    cwd=temp_dir,
                    capture_output=True,
                    text=True,
                    env=os.environ,
                    creationflags=subprocess.CREATE_NO_WINDOW
                )
                print(f"pdflatex pass {i+1} returncode={proc.returncode}")
                if proc.stdout:
                    print("pdflatex stdout:", proc.stdout)
                if proc.stderr:
                    print("pdflatex stderr:", proc.stderr)
                
                # Check for errors after each run
                if proc.returncode != 0:
                    # Dump .log for debugging
                    log_path = os.path.join(temp_dir, 'diagram.log')
                    if os.path.exists(log_path):
                        print("----- diagram.log -----")
                        with open(log_path, 'r', encoding='utf-8', errors='ignore') as logf:
                            print(logf.read())
                        print("----- end diagram.log -----")
                    
                    print("LaTeX compilation failed.")
                    if debug:
                        print("Temp dir preserved at:", temp_dir)
                    return None

            # Give filesystem a moment on Windows
            time.sleep(0.2)

            pdf_path = os.path.join(temp_dir, 'diagram.pdf')
            if not os.path.exists(pdf_path):
                print("Expected PDF not found:", pdf_path)
                if debug:
                    print("Debug mode ON — temp dir preserved at:", temp_dir)
                return None

            png_path = os.path.join(temp_dir, 'diagram.png')
            
            # Try multiple ways to find pdftoppm
            poppler_paths = [
                shutil.which('pdftoppm'),
                r"C:\Users\vishn\Downloads\Release-25.07.0-0\poppler-25.07.0\Library\bin\pdftoppm.exe",
                r"C:\Program Files\poppler-25.07.0\Library\bin\pdftoppm.exe",
            ]
            
            converted_with_poppler = False
            for poppler_path in [p for p in poppler_paths if p]:
                try:
                    # First try direct PNG output (pdftoppm -png)
                    result = subprocess.run(
                        [poppler_path, "-png", "-r", "300", "-singlefile", pdf_path, os.path.join(temp_dir, 'diagram')],
                        check=True,
                        capture_output=True,
                        text=True,
                        creationflags=subprocess.CREATE_NO_WINDOW
                    )
                    
                    # Check if the output file was created
                    if os.path.exists(png_path):
                        converted_with_poppler = True
                        break
                        
                    # If not, try the old method with numbered output
                    result = subprocess.run(
                        [poppler_path, "-png", "-r", "300", pdf_path, os.path.join(temp_dir, 'diagram')],
                        check=True,
                        capture_output=True,
                        text=True,
                        creationflags=subprocess.CREATE_NO_WINDOW
                    )
                    
                    # Look for the output file with -1 suffix
                    png_path = os.path.join(temp_dir, 'diagram-1.png')
                    if os.path.exists(png_path):
                        converted_with_poppler = True
                        break
                        
                except (subprocess.CalledProcessError, FileNotFoundError) as e:
                    print(f"Error with pdftoppm at {poppler_path}: {e}")
                    continue
            
            # If we couldn't convert using pdftoppm, try using pdf2image as fallback
            png_bytes = None
            if not converted_with_poppler:
                try:
                    from pdf2image import convert_from_path
                    images = convert_from_path(pdf_path, dpi=300)
                    if images:
                        img_byte_arr = BytesIO()
                        images[0].save(img_byte_arr, format='PNG')
                        png_bytes = img_byte_arr.getvalue()
                    else:
                        raise Exception("No pages found in PDF")
                except ImportError:
                    print("pdf2image library not found. Please install it with 'pip install pdf2image'.")
                except Exception as e:
                    print(f"PDF to PNG conversion failed with pdf2image: {e}")
                    if debug:
                        print("Debug mode ON — temp dir preserved at:", temp_dir)
                    return None
            else:
                # Read the PNG file that was created by pdftoppm
                with open(png_path, 'rb') as f:
                    png_bytes = f.read()

            # cleanup unless debugging
            if not debug:
                try:
                    shutil.rmtree(temp_dir)
                except Exception as e:
                    print("Warning: failed to remove temp dir:", e)
            elif debug:
                print("Debug mode ON — temp dir preserved at:", temp_dir)

            return png_bytes

        except Exception as e:
            print(f"Error compiling LaTeX to image: {e}")
            if debug:
                print("Temp dir preserved at:", temp_dir)
            return None

    def split_questions(self, text):
        """Split the generated text into individual questions and clean up formatting."""
        # Split by question number pattern (e.g., "Question 1", "Question 2", etc.)
        question_blocks = re.split(r'Question\s+\d+\s*\n', text)
        
        cleaned_questions = []
        for q in question_blocks:
            if not q.strip():
                continue
                
            # Remove any duplicate options (if they appear after the first Options: block)
            options_match = re.search(r'(Options:.*?)(?=\n\n|\Z)', q, re.DOTALL)
            if options_match:
                # Only keep content up to the end of the first Options: block
                q = q[:options_match.end()]
                
            # Clean up any remaining markers or separators
            q = re.sub(r'-{3,}', '', q)  # Remove separator lines
            q = q.strip()
            
            if q:  # Only add non-empty questions
                cleaned_questions.append(q)
                
        return cleaned_questions

    def needs_diagram(self, question_text):
        """Ask the LLM if this question would benefit from a diagram."""
        try:
            prompt = (
                "Please analyze the question {question_text}. If to explain the question to the student a diagram is needed to be generated in addition to the question then respond with 'YES' otherwise if the diagram is not needed then respond with 'NO'"
            ).format(question_text=question_text)
            
            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=50,
                    temperature=0.1,  # Very low temperature for deterministic yes/no
                ),
            )
            return 'yes' in response.text.lower()
            
        except Exception as e:
            print(f"Error checking if diagram needed: {str(e)}")
            return False

    def generate_diagram(self, question_text):
        """Generate a LaTeX TikZ diagram for the given question."""
        try:
            prompt = (
                "Create a minimal LaTeX TikZ diagram that would help illustrate the following question.\n"
                f"Question:\n{question_text}\n\n"
                "In order to generate the diagram first look at the question and the diagram should explain the question itself explicitly to make it easy for the student to understand, it should not try to solve the question or explain the answer."
                "Return ONLY the LaTeX code for the diagram, wrapped in a complete document structure.\n"
                '```\n'
                '\\documentclass[tikz,border=3pt]{standalone}\n'
                '\\usepackage{tikz}\n'
                '\\usetikzlibrary{arrows.meta,positioning,calc}\n'
                '\\begin{document}\n'
                '\\begin{tikzpicture}[scale=1]\n'
                '% Your TikZ code here\n'
                '\\end{tikzpicture}\n'
                '\\end{document}\n'
                '```'
            )
            
            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=1000,
                    temperature=0.3,
                ),
            )
            return response.text.strip()
            
        except Exception as e:
            print(f"Error generating diagram: {str(e)}")
            return None

    def ask_gpt(self, prompt, num_questions, chapters=None):
        """
        Send a prompt to Google Gemini 1.5 Flash API and get a response.

        Args:
            prompt (str): The main prompt for question generation
            num_questions (int): The number of questions to generate
            chapters (list, optional): List of chapters to focus on. Defaults to None.

        Returns:
            list: List of dictionaries containing questions, options, and diagrams
        """
        try:
            # Handle chapter context
            if chapters and isinstance(chapters, list) and len(chapters) > 0:
                chapter_list = ", ".join([str(chap).strip() for chap in chapters if str(chap).strip()])
                chapter_focus = chapter_list
            else:
                chapter_focus = "All relevant chapters"

            # Phase 1: Generate questions without diagrams
            phase1_prompt = f"""
You are a professional **JEE & NEET Question Generator**.

INSTRUCTIONS:
1. Generate exactly {num_questions} high-quality MCQs based on the provided content.
2. DO NOT include any diagrams in the questions initially.
3. Focus on creating clear, unambiguous questions that test important concepts.
4. Format each question with exactly 4 options (A-D).
5. Tag each question with [Chapter X] if chapters are specified.
6. Use $$ for equations, each on its own line.
7. Do NOT include answers, solutions, or hints.


OUTPUT FORMAT:
Question 1
[Chapter X]  (if applicable)
[Question text here]

Options:
A) [Option 1]
B) [Option 2]
C) [Option 3]
D) [Option 4]

---------------------------------------------

CONTEXT TO USE:
{prompt}

CHAPTER FOCUS:
{chapter_focus}
"""

            print("Generating questions...")
            response = self.model.generate_content(
                phase1_prompt,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=4000,
                    temperature=0.3,
                    top_p=0.9,
                ),
            )
            
            # Split the response into individual questions
            questions_text = response.text.strip()
            question_blocks = self.split_questions(questions_text)
            
            # Process each question to add diagrams if needed
            processed_questions = []
            for i, question_text in enumerate(question_blocks, 1):
                print(f"\nProcessing question {i}/{len(question_blocks)}...")
                print(f'Question text: {question_text}')
                
                # Check if this question needs a diagram
                needs_diag = True
                print(f"needs_diag: {needs_diag}")
                diagram_latex = None
                diagram_image = None
                
                if needs_diag:
                    if not self.latex_available:
                        print("  LaTeX compiler not available. Skipping diagram generation.")
                        print("  Please install a LaTeX distribution (like MiKTeX) to enable diagram generation.")
                        needs_diag = False
                    else:
                        print("  Generating diagram...")
                        diagram_latex = self.generate_diagram(question_text)
                        if diagram_latex:
                            diagram_latex = self._clean_latex_code(diagram_latex)
                            print("  Compiling diagram...")
                            print(f'LaTeX code:\n{diagram_latex}')
                            diagram_image = self.compile_latex_to_image(diagram_latex)
                            if diagram_image:
                                print("  Diagram compiled successfully")
                            else:
                                print("  Failed to compile diagram")
                
                # Add to processed questions
                processed_questions.append({
                    'number': i,
                    'text': question_text,
                    'has_diagram': needs_diag,
                    'diagram_latex': diagram_latex,
                    'diagram_image': diagram_image if diagram_image else None
                })
            
            return processed_questions

        except Exception as e:
            return [{'error': f"Failed to generate questions: {str(e)}"}]