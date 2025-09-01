import os
import subprocess
import tempfile
import re
from datetime import datetime
from docx import Document
import openai  # Make sure to import openai if not already imported
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from rest_framework.views import APIView
from rest_framework.views import APIView as BaseAPIView
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework import status
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from django.conf import settings
from django.core.files.storage import default_storage
from .text_ai_gemini import OpenAIHelper
from .equation_utils import process_text_with_equations, render_equation
import urllib.parse
import traceback
import base64
import shutil
import re
import io
import base64
from io import BytesIO
from django.http import HttpResponse, FileResponse, JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from matplotlib import pyplot as plt
from matplotlib import mathtext

@api_view(['GET'])
@permission_classes([AllowAny])
def test_equation(request):
    """Test endpoint to verify equation rendering."""
    try:
        # Test with a simple equation
        equation = r"x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}"
        
        # Render the equation
        eq_image = render_equation(equation)
        
        if eq_image:
            # Return the image directly
            response = HttpResponse(eq_image.getvalue(), content_type='image/png')
            response['Content-Disposition'] = 'inline; filename=equation.png'
            return response
        else:
            return Response(
                {'error': 'Failed to render equation'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
            
    except Exception as e:
        return Response(
            {'error': f'Error rendering equation: {str(e)}'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
def repair_latex_diagram(latex_code, error_log):
    """Send the LaTeX code and error log to an LLM for repair."""
    try:
        print("\n" + "="*80)
        print("ATTEMPTING TO REPAIR LATEX DIAGRAM")
        print("-"*40)
        print("ORIGINAL LATEX CODE:")
        print(latex_code)
        print("-"*40)
        print("COMPILATION ERRORS:")
        print(error_log)
        print("="*80 + "\n")
        
        # Prepare the prompt for the LLM
        prompt = f"""
        The following LaTeX code for a diagram failed to compile. Please fix any syntax errors and ensure it's a complete, compilable LaTeX document.
        
        ERROR LOG:
        {error_log}
        
        ORIGINAL LATEX CODE:
        ```latex
        {latex_code}
        ```
        
        INSTRUCTIONS:
        1. Fix all compilation errors
        2. Ensure it's a complete LaTeX document
        3. Only return the fixed code in a code block
        4. No explanations or additional text
        
        FIXED LATEX CODE:
        """
        
        # Initialize Gemini client
        import google.generativeai as genai
        from decouple import config
        
        # Configure Gemini
        genai.configure(api_key=config("GEMINI_API_KEY"))
        model = genai.GenerativeModel('gemini-1.5-pro')
        
        # Call Gemini
        response = model.generate_content(
            [
                "You are a LaTeX expert that fixes compilation errors in TikZ diagrams. Return only the fixed LaTeX code, no explanations.",
                prompt
            ],
            generation_config={
                "temperature": 0.2,
                "max_output_tokens": 2000,
            }
        )
        
        # Extract the fixed LaTeX code from the response
        fixed_code = response.text.strip()
        
        # Clean up the response to extract just the LaTeX code
        if '```latex' in fixed_code:
            fixed_code = fixed_code.split('```latex')[1].split('```')[0].strip()
        elif '```' in fixed_code:
            fixed_code = fixed_code.split('```')[1].split('```')[0].strip()
            
        return fixed_code
        
    except Exception as e:
        print(f"Error in repair_latex_diagram: {e}")
        return None

def find_xelatex():
    """Find the xelatex executable in common locations."""
    # Common paths where xelatex might be installed
    possible_paths = [
        r'C:\Program Files\MiKTeX\miktex\bin\x64\xelatex.exe',
        r'C:\Program Files\MiKTeX 2.9\miktex\bin\x64\xelatex.exe',
        r'C:\Users\vishn\AppData\Local\Programs\MiKTeX\miktex\bin\x64\xelatex.exe',
        r'C:\Users\vishn\AppData\Local\Programs\MiKTeX\miktex\bin\xelatex.exe',
        'xelatex'  # Try if it's in PATH
    ]
    
    for path in possible_paths:
        if os.path.exists(path) or path == 'xelatex':
            try:
                # Test if the binary works
                result = subprocess.run(
                    [path, '--version'],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if result.returncode == 0:
                    print(f"Found XeLaTeX at: {path}")
                    return path
            except:
                continue
    
    raise Exception("XeLaTeX not found. Please ensure MiKTeX is installed and added to PATH")

def compile_latex_diagram(latex_code, temp_dir, max_retries=2):
    """Compile LaTeX code with retry mechanism and automatic error correction."""
    try:
        xelatex_path = find_xelatex()
    except Exception as e:
        error_msg = f"Failed to find XeLaTeX: {str(e)}\n"
        error_msg += "Please ensure MiKTeX is installed and xelatex is in your PATH\n"
        error_msg += "Download MiKTeX from: https://miktex.org/download\n"
        return None, error_msg
    
    tex_path = os.path.join(temp_dir, 'diagram.tex')
    pdf_path = os.path.join(temp_dir, 'diagram.pdf')
    
    # Ensure the LaTeX code is a complete document
    if not '\\documentclass' in latex_code:
        latex_code = f'''
        \\documentclass[border=2pt]{{standalone}}
        \\usepackage[utf8]{{inputenc}}
        \\usepackage[T1]{{fontenc}}
        \\usepackage{{amsmath, amssymb}}
        \\usepackage{{tikz}}
        \\usetikzlibrary{{arrows.meta, positioning, calc}}
        \\begin{{document}}
        \\sffamily
        \\setlength{{\\parindent}}{{0pt}}
        \\setlength{{\\fboxsep}}{{0pt}}
        {latex_code}
        \\end{{document}}
        '''
    
    for attempt in range(max_retries + 1):
        try:
            # Write the LaTeX code to a file
            with open(tex_path, 'w', encoding='utf-8') as f:
                f.write(latex_code)
            
            # Run xelatex
            result = subprocess.run(
                [xelatex_path, 
                 '-interaction=nonstopmode',
                 f'-output-directory={temp_dir}',
                 tex_path],
                capture_output=True,
                text=True,
                cwd=temp_dir,
                timeout=30
            )
            
            # If compilation was successful, return the PDF path
            if os.path.exists(pdf_path):
                # Run a second time to resolve references
                subprocess.run(
                    [xelatex_path, 
                     '-interaction=nonstopmode',
                     f'-output-directory={temp_dir}',
                     tex_path],
                    capture_output=True,
                    cwd=temp_dir,
                    timeout=30
                )
                return pdf_path, None
                
            # If we have errors and can retry, try to fix the LaTeX
            if attempt < max_retries:
                print(f"LaTeX compilation failed, attempting to repair (attempt {attempt + 1}/{max_retries})")
                print(f"Errors: {result.stderr}")
                fixed_code = repair_latex_diagram(latex_code, result.stderr)
                if fixed_code and fixed_code != latex_code:
                    latex_code = fixed_code
                    print("Retrying with fixed LaTeX code...")
                    continue
        
        except Exception as e:
            print(f"Error during LaTeX compilation (attempt {attempt + 1}): {e}")
            if attempt == max_retries:
                return None, str(e)
    
    return None, "Maximum retry attempts reached"

def render_equation(equation, display_style=False):
    """
    Render a LaTeX equation as an image with proper math mode handling.
    
    Args:
        equation (str): LaTeX equation (without $$ or \( \) delimiters)
        display_style (bool): Whether to use display style (larger, centered) or inline style
        
    Returns:
        BytesIO: PNG image data of the rendered equation
    """
    try:
        # Clean up the equation
        equation = equation.strip()
        
        # Remove any existing math mode delimiters
        if equation.startswith('$') and equation.endswith('$'):
            equation = equation[1:-1].strip()
        
        # Remove any displaystyle commands
        equation = equation.replace('\\displaystyle', '').strip()
        
        # Use Agg backend which doesn't require a display
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        
        # Configure math text rendering
        plt.rcParams['mathtext.fontset'] = 'cm'  # Use Computer Modern font
        plt.rcParams['mathtext.rm'] = 'serif'    # Use serif font for math
        
        # Create figure with optimized dimensions for text flow
        fig = plt.figure(figsize=(10, 1.0))  # Slightly taller for better equation rendering
        fig.patch.set_alpha(0.0)  # Fully transparent background
        plt.rcParams['axes.facecolor'] = 'none'  # Ensure transparent background
        
        # Add the equation with proper math mode delimiters
        math_text = f'${equation}$'
        
        # Add text with optimal settings for readability
        plt.text(0.02, 0.5, math_text, 
                fontsize=22,  # Increased font size for better readability
                color='black',  # Ensure black text for contrast
                bbox=dict(facecolor='none', edgecolor='none', pad=0),
                usetex=False,  # Don't use LaTeX rendering
                verticalalignment='center',
                horizontalalignment='left')
        
        # Remove axes and set tight layout
        plt.axis('off')
        plt.tight_layout(pad=0.1)
        
        # Save to buffer with high DPI
        buf = io.BytesIO()
        plt.savefig(
            buf,
            format='png',
            dpi=300,  # Higher DPI for better quality
            bbox_inches='tight',
            pad_inches=0.1,
            transparent=True,
            facecolor='none',
            edgecolor='none'
        )
        plt.close(fig)
        buf.seek(0)
        return buf
        
    except Exception as e:
        print(f"Error rendering equation '{equation}': {str(e)}")
        # Fallback: return a transparent image with error text
        try:
            fig = plt.figure(figsize=(6, 0.5))
            plt.text(0.05, 0.5, f'[Error: {str(e)[:50]}...]',
                    fontsize=10, color='red')
            plt.axis('off')
            buf = io.BytesIO()
            plt.savefig(buf, format='png', dpi=100, bbox_inches='tight', transparent=True)
            plt.close(fig)
            buf.seek(0)
            return buf
        except:
            # Last resort: return a small transparent image
            from PIL import Image
            img = Image.new('RGBA', (1, 1), (0, 0, 0, 0))
            buf = io.BytesIO()
            img.save(buf, format='PNG')
            buf.seek(0)
            return buf

def process_text_with_equations(text):
    """
    Process text and replace LaTeX equations (both $$...$$ and \(...\)) with rendered images.
    
    Args:
        text (str): Input text containing LaTeX equations
        
    Returns:
        str: HTML with equations replaced by image tags
    """
    import re
    from django.utils.html import escape
    from django.core.files.base import ContentFile
    from django.core.files.storage import default_storage
    
    # Process display math ($$...$$)
    def replace_display_math(match):
        equation = match.group(1).strip()
        img_data = render_equation(equation, display_style=True)
        if img_data:
            # Save the image to media directory
            filename = f'equations/eq_{hash(equation)}.png'
            default_storage.save(filename, ContentFile(img_data.getvalue()))
            return f'<img src="{settings.MEDIA_URL}{filename}" class="math-equation" style="display: block; margin: 0.5em 0;" />'
        return match.group(0)
    
    # Process inline math (\(...\))
    def replace_inline_math(match):
        equation = match.group(1).strip()
        img_data = render_equation(equation, display_style=False)
        if img_data:
            # Save the image to media directory
            filename = f'equations/inline_eq_{hash(equation)}.png'
            default_storage.save(filename, ContentFile(img_data.getvalue()))
            return f'<img src="{settings.MEDIA_URL}{filename}" class="math-equation" style="vertical-align: middle;" />'
        return match.group(0)
    
    # First process display math ($$...$$)
    text = re.sub(r'\$\$(.*?)\$\$', replace_display_math, text, flags=re.DOTALL)
    
    # Then process inline math (\(...\))
    text = re.sub(r'\\((?:\[.*?\])?\(.*?\\))', replace_inline_math, text)
    
    return text

# Define save location for generated DOCX files
SAVE_DIR = os.path.join(settings.MEDIA_ROOT, "generated_test_papers/")

class GenerateTestPaperView(APIView):
    parser_classes = (MultiPartParser, FormParser)
    
    def get_parsers(self):
        if self.request.method == 'POST':
            return [MultiPartParser(), FormParser()]
        return super().get_parsers()
        
    def _add_html_to_paragraph(self, doc, paragraph, html):
        """
        Helper method to add HTML content to a paragraph, handling equations.
        """
        from bs4 import BeautifulSoup
        
        # If there's no HTML, just add the text
        if not html or not isinstance(html, str):
            return
            
        # Parse the HTML
        soup = BeautifulSoup(html, 'html.parser')
        
        # Process each element
        for elem in soup.children:
            if elem.name == 'img' and 'class' in elem.attrs and 'math-equation' in elem['class']:
                # Handle math equation images
                img_path = elem.get('src', '').replace(settings.MEDIA_URL, '')
                if img_path and default_storage.exists(img_path):
                    with default_storage.open(img_path, 'rb') as img_file:
                        # Add the image to the document
                        run = paragraph.add_run()
                        run.add_picture(img_file, width=Inches(1.5) if 'inline' in img_path else Inches(3))
            else:
                # Add regular text
                text = str(elem)
                # Remove any remaining HTML tags
                text = re.sub(r'<[^>]*>', '', text)
                if text.strip():
                    paragraph.add_run(text)
                    run.font.size = Pt(12)
                    run.font.name = 'Times New Roman'

    def _add_math_content(self, paragraph, text):
        """
        Helper method to add text with math expressions to a paragraph.
        Processes the text to find and render LaTeX equations.
        """
        if not text:
            return
            
        # Ensure equations directory exists
        equations_dir = os.path.join(settings.MEDIA_ROOT, 'equations')
        os.makedirs(equations_dir, exist_ok=True)
            
        # Split text by LaTeX delimiters
        parts = re.split(r'(\$\$.*?\$\$|\\(?:\[.*?\])?\(.*?\\\))', text, flags=re.DOTALL)
        
        for part in parts:
            if not part:
                continue
                
            try:
                # Check if this is a math expression
                if part.startswith('$$') and part.endswith('$$'):
                    # Display math - ensure it flows with text
                    equation = part[2:-2].strip()
                    # Use inline style to maintain flow
                    img_data = render_equation(equation, display_style=False)
                    if img_data:
                        # Create a unique filename for the equation
                        filename = f'eq_{abs(hash(equation))}.png'
                        img_path = os.path.join(equations_dir, filename)
                        
                        # Save the image
                        with open(img_path, 'wb') as f:
                            f.write(img_data.getvalue())
                        
                        # Add equation inline with text, no breaks
                        run = paragraph.add_run()
                        try:
                            # Add equation with optimal size for readability
                            run.add_picture(img_path, width=Inches(4.5))  # Larger size for better readability
                        except Exception as e:
                            print(f"Error adding display equation to document: {e}")
                            run.text = f"[Equation: {equation}]"
                    else:
                        paragraph.add_run(f"[Error rendering: {equation}]")
                        
                elif part.startswith('\\(') and part.endswith('\\)'):
                    # Inline math - ensure it flows with text
                    equation = part[2:-2].strip()
                    img_data = render_equation(equation, display_style=False)
                    # Ensure transparent background
                    if img_data:
                        # Create a unique filename for the equation
                        filename = f'inline_eq_{abs(hash(equation))}.png'
                        img_path = os.path.join(equations_dir, filename)
                        
                        # Save the image
                        with open(img_path, 'wb') as f:
                            f.write(img_data.getvalue())
                        
                        # Add inline equation with no extra spacing
                        run = paragraph.add_run()
                        try:
                            # Add equation inline with increased size
                            run.add_picture(img_path, width=Inches(5))  # Larger size, no spacing
                        except Exception as e:
                            print(f"Error adding equation image to document: {e}")
                            run.text = f"[Equation: {equation}]"
                    else:
                        paragraph.add_run(f"[Error rendering: {equation}]")
                        
                else:
                    # Regular text - add with proper formatting
                    run = paragraph.add_run(part)
                    run.font.name = 'Times New Roman'
                    run.font.size = Pt(12)
                    
            except Exception as e:
                print(f"Error processing math content: {e}")
                paragraph.add_run(part)  # Add the raw text if there's an error

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter("school_name", openapi.IN_FORM, type=openapi.TYPE_STRING, required=True, description="Name of the school"),
            openapi.Parameter("academic_year", openapi.IN_FORM, type=openapi.TYPE_STRING, required=True, enum=["2023-2024", "2024-2025", "2025-2026", "2026-2027"], description="Academic Year"),
            openapi.Parameter("class", openapi.IN_FORM, type=openapi.TYPE_STRING, required=True, enum=["11", "12"], description="Class (11 or 12)"),
            openapi.Parameter("chapters", openapi.IN_FORM, type=openapi.TYPE_STRING, required=True, description="Comma-separated list of chapters to include in the quiz"),
            openapi.Parameter("exam_type", openapi.IN_FORM, type=openapi.TYPE_STRING, required=True, enum=["Unit Test 1", "Unit Test 2", "Quarterly", "Unit Test 3", "Unit Test 4", "Half Yearly", "Unit Test 5", "Unit Test 6", "Finals", "Vector Test", "JEE Mains", "JEE Advanced"], description="Type of examination"),
            openapi.Parameter("subject", openapi.IN_FORM, type=openapi.TYPE_STRING, required=True, description="Subject of the test paper"),
            openapi.Parameter("target_exam_date", openapi.IN_FORM, type=openapi.TYPE_STRING, format=openapi.FORMAT_DATE, example="25/12/2025", required=True, description="Target Exam Date (DD/MM/YYYY)"),
            openapi.Parameter("difficulty_level", openapi.IN_FORM, type=openapi.TYPE_STRING, required=True, enum=["Low", "Medium", "High"], description="Difficulty level of the questions"),
            openapi.Parameter("mcq_count", openapi.IN_FORM, type=openapi.TYPE_INTEGER, required=False, description="Number of MCQs (0 if not specified)"),
            openapi.Parameter("mcq_marks", openapi.IN_FORM, type=openapi.TYPE_INTEGER, required=False, description="Marks per MCQ (0 if not specified)"),
            openapi.Parameter("essay_count", openapi.IN_FORM, type=openapi.TYPE_INTEGER, required=False, description="Number of essay questions (0 if not specified)"),
            openapi.Parameter("essay_marks", openapi.IN_FORM, type=openapi.TYPE_INTEGER, required=False, description="Marks per essay question (0 if not specified)"),
            openapi.Parameter("numerical_count", openapi.IN_FORM, type=openapi.TYPE_INTEGER, required=False, description="Number of numerical problems (0 if not specified)"),
            openapi.Parameter("numerical_marks", openapi.IN_FORM, type=openapi.TYPE_INTEGER, required=False, description="Marks per numerical problem (0 if not specified)"),
            openapi.Parameter("content_type", openapi.IN_FORM, type=openapi.TYPE_STRING, required=True, enum=["text", "file"], description="Type of content input: 'text' or 'file'"),
            openapi.Parameter("content", openapi.IN_FORM, type=openapi.TYPE_STRING, required=False, description="Free text content for quiz generation (if content_type is 'text')"),
            openapi.Parameter("file", openapi.IN_FORM, type=openapi.TYPE_FILE, required=False, description="Upload a text file (TXT, DOCX, PDF) containing quiz content (if content_type is 'file')"),
        ],
        responses={
            200: openapi.Response("Test paper generated successfully", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'message': openapi.Schema(type=openapi.TYPE_STRING, description="Success message."),
                    'docx_file_url': openapi.Schema(type=openapi.TYPE_STRING, description="Public URL to the generated DOCX file.")
                }
            )),
            400: openapi.Response("Bad Request", openapi.Schema(type=openapi.TYPE_OBJECT, properties={'error': openapi.Schema(type=openapi.TYPE_STRING)})),
            500: openapi.Response("Internal Server Error", openapi.Schema(type=openapi.TYPE_OBJECT, properties={'error': openapi.Schema(type=openapi.TYPE_STRING)})),
        },
    )
    def post(self, request):
        try:
            # Ensure we're getting multipart form data
            if not request.content_type.startswith('multipart/form-data'):
                return Response(
                    {"error": "Content-Type must be multipart/form-data"},
                    status=status.HTTP_400_BAD_REQUEST
                )
                
            # --- 1. Extract and Validate Input Parameters ---
            school_name = request.data.get("school_name")
            academic_year = request.data.get("academic_year")
            raw_selected_class = request.data.get("class")
            selected_section = request.data.get("section")
            selected_exam = request.data.get("exam_type")
            subject = request.data.get("subject")
            target_exam_date = request.data.get("target_exam_date")
            difficulty_level = request.data.get("difficulty_level")
            chapters = request.data.get("chapters", "").split(',')
            
            # --- NORMALIZATION & DEBUG START ---
            print("--- DEBUG: Received API Request ---")
            print(f"Received exam_type: '{selected_exam}'")
            
            # Normalize the incoming exam type string
            if isinstance(selected_exam, str):
                # Use a regex to insert a space between a letter and a digit
                selected_exam = re.sub(r'([a-zA-Z])(\d)', r'\1 \2', selected_exam)
                # Then replace underscores with spaces
                selected_exam = selected_exam.replace('_', ' ')
                # The .title() method was removed to avoid incorrect capitalization of 'JEE' as 'Jee'.
                print(f"--- DEBUG: Normalized exam_type to: '{selected_exam}' ---")
            # --- DEBUG END ---

            class_match = re.search(r'\d+', raw_selected_class)
            if class_match:
                selected_class = class_match.group(0)
            else:
                return Response({"error": "Invalid Class format received. Expected 'Class X'."}, status=status.HTTP_400_BAD_REQUEST)

            mcq_count_str = request.data.get("mcq_count", '0')
            mcq_marks_str = request.data.get("mcq_marks", '0')
            essay_count_str = request.data.get("essay_count", '0')
            essay_marks_str = request.data.get("essay_marks", '0')
            numerical_count_str = request.data.get("numerical_count", '0')
            numerical_marks_str = request.data.get("numerical_marks", '0')

            try:
                mcq_count = int(mcq_count_str)
                mcq_marks = int(mcq_marks_str)
                essay_count = int(essay_count_str)
                essay_marks = int(essay_marks_str)
                numerical_count = int(numerical_count_str)
                numerical_marks = int(numerical_marks_str)
            except ValueError:
                return Response({"error": "Question counts or marks must be valid numbers."}, status=status.HTTP_400_BAD_REQUEST)

            content_type = request.data.get("content_type")
            free_text_content = request.data.get("content")
            uploaded_file = request.FILES.get("file")

            required_fields = {
                "school_name": school_name, "academic_year": academic_year,
                "class": selected_class,
                "chapters": chapters,
                "exam_type": selected_exam, "subject": subject,
                "target_exam_date": target_exam_date, "difficulty_level": difficulty_level
            }
            for field_name, value in required_fields.items():
                if not value:
                    return Response({"error": f"{field_name.replace('_', ' ').title()} is required."}, status=status.HTTP_400_BAD_REQUEST)

            # Validate dropdown values against expected options
            academic_year_options = ["2023-2024", "2024-2025", "2025-2026", "2026-2027"]
            class_options = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"]
            exam_type_options = ["Unit Test 1", "Unit Test 2", "Quarterly", "Unit Test 3", "Unit Test 4", "Half Yearly", "Unit Test 5", "Unit Test 6", "Finals", "Vector Test", "JEE Mains", "JEE Advanced"]
            difficulty_options = ["Low", "Medium", "High"]

            if academic_year not in academic_year_options:
                return Response({"error": "Invalid Academic Year selected."}, status=status.HTTP_400_BAD_REQUEST)
            if selected_class not in class_options:
                return Response({"error": "Invalid Class selected."}, status=status.HTTP_400_BAD_REQUEST)
            
            if selected_exam not in exam_type_options:
                return Response({"error": "Invalid Exam Type selected."}, status=status.HTTP_400_BAD_REQUEST)
            
            if difficulty_level not in difficulty_options:
                return Response({"error": "Invalid Difficulty Level selected."}, status=status.HTTP_400_BAD_REQUEST)

            # Validate date format
            try:
                datetime.strptime(target_exam_date, "%d/%m/%Y")
            except ValueError:
                return Response({"error": "Invalid date format for Target Exam Date. Expected DD/MM/YYYY."}, status=status.HTTP_400_BAD_REQUEST)

            # Validate content type and content presence
            if content_type not in ["text", "file"]:
                return Response({"error": "Invalid content_type. Must be 'text' or 'file'."}, status=status.HTTP_400_BAD_REQUEST)
            if content_type == "text" and not free_text_content:
                return Response({"error": "Free text content is required when content_type is 'text'."}, status=status.HTTP_400_BAD_REQUEST)
            if content_type == "file" and not uploaded_file:
                return Response({"error": "File is required when content_type is 'file'."}, status=status.HTTP_400_BAD_REQUEST)

            # --- 2. Process Content (Text or File) ---
            content_to_analyze = ""
            if content_type == "file":
                valid_extensions = (".txt", ".docx", ".pdf")
                if not uploaded_file.name.lower().endswith(valid_extensions):
                    return Response({"error": "Unsupported file format. Use TXT, DOCX, or PDF for content upload."}, status=status.HTTP_400_BAD_REQUEST)
                try:
                    if uploaded_file.name.endswith(".txt"):
                        content_to_analyze = uploaded_file.read().decode("utf-8")
                    elif uploaded_file.name.endswith(".docx"):
                        doc = Document(BytesIO(uploaded_file.read()))
                        content_to_analyze = "\n".join([para.text for para in doc.paragraphs])
                    elif uploaded_file.name.endswith(".pdf"):
                        reader = PyPDF2.PdfReader(BytesIO(uploaded_file.read()))
                        content_to_analyze = "\n".join([page.extract_text() for page in reader.pages if page.extract_text()])
                except Exception as e:
                    traceback.print_exc()
                    return Response({"error": f"Failed to read uploaded file: {str(e)}"}, status=status.HTTP_400_BAD_REQUEST)
            else: # content_type == "text"
                content_to_analyze = free_text_content

            if not content_to_analyze.strip():
                return Response({"error": "Provided content (text or file) is empty."}, status=status.HTTP_400_BAD_REQUEST)

            # --- 3. Initialize AI Helper and Construct Prompt ---
            try:
                ai_helper = OpenAIHelper()
            except Exception as e:
                traceback.print_exc()
                return Response({"error": f"Failed to initialize AI helper: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

            prompt_parts = [
                f"Create a {difficulty_level.lower()} difficulty test paper for {subject} (Class {selected_class}) - {selected_exam}.",
                f"School: {school_name}, Academic Year: {academic_year}",
                f"Target Exam Date: {target_exam_date}",
                f"Chapters: {', '.join(chapters) if chapters else 'All chapters'}",
                "\nINSTRUCTIONS:",
                "1. Questions should be clear, concise, and error-free.",
                "2. Include a mix of theoretical and numerical questions.",
                "3. For numerical questions, provide all necessary data.",
                "4. Ensure questions cover the specified chapters evenly.",
                "5. For questions requiring a diagram, use the format: [DIAGRAM:type=tikz] on one line, followed by the TikZ code on the next line. Example: \\draw (0,0) circle (1cm);",
                "6. Provide detailed, step-by-step solutions for all numerical problems.",
                "\nQUESTION PAPER FORMAT:"
            ]
            if mcq_count > 0 and mcq_marks > 0:
                prompt_parts.append(f"- {mcq_count} Multiple Choice Questions, each worth {mcq_marks} marks.")
            if essay_count > 0 and essay_marks > 0:
                prompt_parts.append(f"- {essay_count} Essay/Written type Questions, each worth {essay_marks} marks.")
            if numerical_count > 0 and numerical_marks > 0:
                prompt_parts.append(f"- {numerical_count} Numerical Problems, each worth {numerical_marks} marks.")

            prompt_parts.append(f"\nUse the following content as reference: \n\n{content_to_analyze}")
            
            full_prompt = "\n".join(prompt_parts)

            # --- 4. Generate Test Paper Content from AI ---
            try:
                # Add this line before the 'test_paper_content = ai_helper.ask_gpt...' line
                total_questions = mcq_count + essay_count + numerical_count 
                test_paper_content = ai_helper.ask_gpt(full_prompt, num_questions=total_questions, chapters=chapters)
                if not test_paper_content:
                    return Response({"error": "AI did not generate any content for the test paper."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
                # Process the list of questions returned by ask_gpt
                if not test_paper_content or not isinstance(test_paper_content, list):
                    return Response({"error": "Invalid response format from AI."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
                # --- 5. Generate and Save DOCX ---
                try:
                    # Ensure the directory exists
                    os.makedirs(settings.MEDIA_ROOT, exist_ok=True)
                    os.makedirs(os.path.join(settings.MEDIA_ROOT, 'generated_test_papers'), exist_ok=True)
                    
                    # Create a more descriptive filename
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    docx_filename = f"{subject.replace(' ', '_')}_Class{selected_class}_{selected_exam.replace(' ', '_')}_{timestamp}.docx"
                    docx_filepath = os.path.join(settings.MEDIA_ROOT, 'generated_test_papers', docx_filename)
                    
                    print(f"Saving quiz to: {docx_filepath}")  # Debug log

                    document = Document()
                    
                    # Add header
                    header = document.sections[0].header
                    header_para = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
                    header_para.text = f"{school_name} - {academic_year}"
                    header_para.alignment = 1  # Center alignment
                    
                    # Add title
                    title = document.add_heading(level=1)
                    title_run = title.add_run(f"{selected_exam} Examination")
                    title_run.bold = True
                    title.alignment = 1  # Center alignment
                    
                    # Add class and subject info
                    class_info = f"Class: {selected_class}"
                    if selected_section:
                        class_info += f" | Section: {selected_section}"
                    class_info += f" | Subject: {subject}"
                    
                    doc_para = document.add_paragraph()
                    doc_para.add_run(class_info).bold = True
                    
                    # Add date and difficulty
                    date_para = document.add_paragraph()
                    date_para.add_run(f"Date: {target_exam_date} | Difficulty: {difficulty_level}").italic = True
                    
                    document.add_paragraph()  # Add some space

                    # Process each question and add to document
                    for i, question in enumerate(test_paper_content, 1):
                        if not isinstance(question, dict):
                            continue
                            
                        # Add question number and text
                        question_text = question.get('text', '').strip()
                        if question_text:
                            # Add question number as heading
                            q_heading = document.add_heading(level=2)
                            q_heading.add_run(f"Q{i}.").bold = True
                            
                            # Add question text with equation support
                            para = document.add_paragraph()
                            self._add_math_content(para, question_text)
                        
                        # Add diagram if available
                        if question.get('has_diagram') and question.get('diagram_image'):
                            try:
                                img_data = question['diagram_image']
                                if img_data:
                                    img_io = io.BytesIO(img_data)
                                    document.add_picture(img_io, width=Inches(5))
                                    # Center the image
                                    document.paragraphs[-1].alignment = 1  # Center alignment
                            except Exception as e:
                                print(f"Error adding diagram: {e}")
                                error_para = document.add_paragraph("[Diagram could not be displayed]")
                                error_para.italic = True
                        
                        # Add options if available (assuming they're in the question text)
                        # If you have separate options in the question dict, you can add them here
                        
                        # Add marks if available
                        if 'marks' in question:
                            marks_para = document.add_paragraph()
                            marks_para.add_run(f"Marks: {question['marks']}").italic = True
                        
                        document.add_paragraph()  # Add space between questions
                    
                    # Save the document after processing all questions
                    document.save(docx_filepath)
                    
                    # Generate URL for the saved file
                    file_url = request.build_absolute_uri(settings.MEDIA_URL + 'generated_test_papers/' + docx_filename)
                    
                    return Response({
                        'message': 'Test paper generated successfully!',
                        'file_url': file_url,
                        'file_path': docx_filepath
                    }, status=status.HTTP_201_CREATED)
                    
                except Exception as e:
                    traceback.print_exc()
                    return Response({"error": f"Failed to generate test paper: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
            except Exception as e:
                traceback.print_exc()
                return Response({"error": f"Failed to process test paper content: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
        except Exception as e:
            traceback.print_exc()
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

class DownloadQuizFileView(APIView):
    @swagger_auto_schema(
        operation_description="Download a generated quiz file",
        manual_parameters=[
            openapi.Parameter(
                'filename',
                openapi.IN_QUERY,
                description="Name of the file to download",
                type=openapi.TYPE_STRING,
                required=True
            )
        ],
        responses={
            200: 'File download',
            404: 'File not found',
            500: 'Internal server error'
        }
    )
    def get(self, request):
        try:
            filename = request.query_params.get('filename')
            if not filename:
                return Response({"error": "Filename parameter is required"}, status=status.HTTP_400_BAD_REQUEST)
            
            file_path = os.path.join(settings.MEDIA_ROOT, 'generated_test_papers', filename)
            
            if not os.path.exists(file_path):
                return Response({"error": "File not found"}, status=status.HTTP_404_NOT_FOUND)
                
            with open(file_path, 'rb') as f:
                response = HttpResponse(f.read(), content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
                response['Content-Disposition'] = f'attachment; filename="{os.path.basename(file_path)}"'
                return response
                
        except Exception as e:
            traceback.print_exc()
            return Response({"error": f"Failed to download file: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)