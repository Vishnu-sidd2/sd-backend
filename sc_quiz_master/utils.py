import os
import tempfile
import base64
from io import BytesIO
from PIL import Image
import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np

# Set matplotlib to use 'Agg' backend to avoid GUI requirements
mpl.use('Agg')

def generate_diagram(diagram_type, content, format='svg'):
    """
    Generate a diagram based on the type and content
    
    Args:
        diagram_type (str): Type of diagram ('math', 'physics', 'chemistry', 'circuit')
        content (str): Content or description of the diagram
        format (str): Output format ('svg' or 'png')
        
    Returns:
        str: Base64 encoded image data
    """
    try:
        if diagram_type == 'math':
            return _generate_math_diagram(content, format)
        elif diagram_type == 'physics':
            return _generate_physics_diagram(content, format)
        elif diagram_type == 'chemistry':
            return _generate_chemistry_diagram(content, format)
        elif diagram_type == 'circuit':
            return _generate_circuit_diagram(content, format)
        else:
            raise ValueError(f"Unsupported diagram type: {diagram_type}")
    except Exception as e:
        print(f"Error generating {diagram_type} diagram: {str(e)}")
        return None

def _generate_math_diagram(content, format='svg'):
    """Generate a mathematical diagram using matplotlib"""
    fig, ax = plt.subplots(figsize=(6, 4))
    
    # Example: Generate a simple plot based on equation
    try:
        # Try to evaluate the expression
        x = np.linspace(-10, 10, 400)
        y = eval(content, {"__builtins__": None}, {"x": x, "sin": np.sin, "cos": np.cos, 
                                                    "tan": np.tan, "sqrt": np.sqrt, 
                                                    "exp": np.exp, "log": np.log})
        
        ax.plot(x, y)
        ax.set_title('Mathematical Function')
        ax.grid(True)
        
        return _plot_to_base64(fig, format)
    except Exception as e:
        # Fallback: Just display the equation
        ax.text(0.5, 0.5, f"$${content}$$", size=20, ha='center', va='center')
        ax.axis('off')
        return _plot_to_base64(fig, format)

def _generate_physics_diagram(content, format='svg'):
    """Generate a physics diagram (e.g., free body diagrams)"""
    fig, ax = plt.subplots(figsize=(6, 4))
    
    # Add a simple coordinate system
    ax.axhline(0, color='black', linewidth=0.5)
    ax.axvline(0, color='black', linewidth=0.5)
    ax.grid(True, linestyle='--', alpha=0.7)
    
    # Add a title
    ax.set_title('Physics Diagram')
    
    # Add the content as text for now
    ax.text(0.5, 0.5, content, ha='center', va='center', wrap=True)
    
    return _plot_to_base64(fig, format)

def _generate_chemistry_diagram(content, format='svg'):
    """Generate a chemistry diagram (e.g., molecular structures)"""
    fig, ax = plt.subplots(figsize=(6, 4))
    
    # Placeholder for chemistry diagram
    ax.text(0.5, 0.5, f"Chemical Structure: {content}", 
            ha='center', va='center', wrap=True)
    ax.axis('off')
    
    return _plot_to_base64(fig, format)

def _generate_circuit_diagram(content, format='svg'):
    """Generate an electrical circuit diagram"""
    fig, ax = plt.subplots(figsize=(8, 4))
    
    # Placeholder for circuit diagram
    ax.text(0.5, 0.5, f"Circuit Diagram: {content}", 
            ha='center', va='center', wrap=True)
    ax.axis('off')
    
    return _plot_to_base64(fig, format)

def _plot_to_base64(fig, format='svg'):
    """Convert a matplotlib figure to base64 encoded string"""
    img_data = BytesIO()
    
    if format.lower() == 'svg':
        fig.savefig(img_data, format='svg', bbox_inches='tight')
        img_data.seek(0)
        return f"data:image/svg+xml;base64,{base64.b64encode(img_data.getvalue()).decode()}"
    else:  # PNG
        fig.savefig(img_data, format='png', dpi=120, bbox_inches='tight')
        img_data.seek(0)
        return f"data:image/png;base64,{base64.b64encode(img_data.getvalue()).decode()}"
