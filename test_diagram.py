from sc_quiz_master.utils import generate_diagram
import matplotlib.pyplot as plt

# Test math diagram
math_diagram = generate_diagram(
    diagram_type='math',
    content='x**2 + 2*x + 1',
    format='png'
)
print("Math diagram generated:", math_diagram[:100] + "..." if math_diagram else "Failed")

# Test physics diagram
physics_diagram = generate_diagram(
    diagram_type='physics',
    content='Free body diagram of an inclined plane with angle theta',
    format='png'
)
print("Physics diagram generated:", physics_diagram[:100] + "..." if physics_diagram else "Failed")
