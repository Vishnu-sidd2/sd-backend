import re
import io
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import mathtext
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.conf import settings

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
        # Configure math text rendering
        plt.rcParams['mathtext.fontset'] = 'cm'  # Use Computer Modern font
        plt.rcParams['mathtext.rm'] = 'serif'    # Use serif font for math
        
        # Create a figure with appropriate size
        fig = plt.figure(figsize=(6, 0.8) if display_style else (6, 0.4))
        fig.patch.set_alpha(0.0)  # Transparent background
        
        # Add the equation with proper math mode delimiters
        math_text = f'${{\displaystyle {equation}}}$' if display_style else f'${equation}$'
        
        plt.text(0.05, 0.5, math_text, 
                fontsize=14 if display_style else 12,
                usetex=False,  # Don't use LaTeX rendering (avoids system LaTeX dependency)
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
    if not text:
        return ""
        
    # Process display math ($$...$$)
    def replace_display_math(match):
        equation = match.group(1).strip()
        img_data = render_equation(equation, display_style=True)
        if img_data:
            # Save the image to media directory
            filename = f'equations/eq_{abs(hash(equation))}.png'
            default_storage.save(filename, ContentFile(img_data.getvalue()))
            return f'<img src="{settings.MEDIA_URL}{filename}" class="math-equation" style="display: block; margin: 0.5em 0;" />'
        return match.group(0)
    
    # Process inline math (\(...\))
    def replace_inline_math(match):
        equation = match.group(1).strip()
        img_data = render_equation(equation, display_style=False)
        if img_data:
            # Save the image to media directory
            filename = f'equations/inline_eq_{abs(hash(equation))}.png'
            default_storage.save(filename, ContentFile(img_data.getvalue()))
            return f'<img src="{settings.MEDIA_URL}{filename}" class="math-equation" style="vertical-align: middle;" />'
        return match.group(0)
    
    try:
        # First process display math ($$...$$)
        text = re.sub(r'\$\$(.*?)\$\$', replace_display_math, text, flags=re.DOTALL)
        
        # Then process inline math (\(...\))
        text = re.sub(r'\\((?:\[.*?\])?\(.*?\\))', replace_inline_math, text)
    except Exception as e:
        print(f"Error processing equations: {e}")
    
    return text
