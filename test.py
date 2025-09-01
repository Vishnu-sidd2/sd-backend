import requests
import os
import datetime
import shutil
import json
from pathlib import Path

# Server URL - Using the view without matplotlib for DOCX generation
url = "http://localhost:8000/corrector/evaluate-without-matplotlib/"

# Payload with all required parameters
payload = {
    'school_name': 'School Sunshine High School',
    'academic_year': '2025-2026',
    'class': '10',
    'exam_type': 'Unit_Test_1',
    'subject': 'Physics',
    'teacher_roll_number': 'T001',
    'is_handwritten': 'true',
    'save_locally': 'true',
    'include_question_analysis': 'true',  # Include detailed question analysis
    'include_marks': 'true'  # Include marks for each question
}

# Prepare files with proper error handling
try:
    # Make sure the files exist before trying to open them
    question_file_path = r'C:\Users\vishn\Downloads\questions.pdf'
    answer_file_path = r'C:\Users\vishn\Downloads\Answer_S001.pdf'  # Updated to include roll number in filename
    
    if not os.path.exists(question_file_path):
        raise FileNotFoundError(f"Question file not found: {question_file_path}")
    if not os.path.exists(answer_file_path):
        raise FileNotFoundError(f"Answer file not found: {answer_file_path}")
    
    # Open files with proper error handling
    with open(question_file_path, 'rb') as qf, open(answer_file_path, 'rb') as af:
        # Use a filename with a valid roll number format that exists in the database
        files = [
            ('question_file', ('question.pdf', qf, 'application/pdf')),
            ('files', ('Answer_S001.pdf', af, 'application/pdf'))  # Ensure exact case matches the saved file
        ]
        
        # Make the request with timeout
        response = requests.post(
            url, 
            data=payload, 
            files=files,
            timeout=30  # 30 seconds timeout
        )
        
        # Print status and full response for debugging
        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        
        # Create output directory with timestamp
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        output_dir = os.path.join('evaluation_results', f'eval_{timestamp}')
        os.makedirs(output_dir, exist_ok=True)
        
        # Save raw response for debugging
        with open(os.path.join(output_dir, 'raw_response.txt'), 'wb') as f:
            f.write(response.content)
            
        # Print full response content for debugging
        try:
            print("\n=== Full Response Content ===")
            print(response.text)
            print("=== End of Response ===\n")
        except Exception as e:
            print(f"Could not decode response content: {str(e)}")
        
        # Also print response headers
        print("\n=== Response Headers ===")
        for header, value in response.headers.items():
            print(f"{header}: {value}")
        print("=====================\n")
        
        # Save original files
        shutil.copy2(question_file_path, os.path.join(output_dir, 'original_question.pdf'))
        shutil.copy2(answer_file_path, os.path.join(output_dir, 'original_answer.pdf'))
        
        # Check content type to determine if it's a DOCX or JSON response
        content_type = response.headers.get('content-type', '')
        
        if 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' in content_type:
            # Save as DOCX
            output_file = os.path.join(output_dir, 'evaluation_report.docx')
            with open(output_file, 'wb') as f:
                f.write(response.content)
            print(f"\n✅ Evaluation report saved as DOCX: {os.path.abspath(output_file)}")
        else:
            # Handle JSON/text response
            output_file = os.path.join(output_dir, 'evaluation_result.json')
            try:
                response_data = response.json()
                with open(output_file, 'w') as f:
                    json.dump(response_data, f, indent=2)
                print(f"\nℹ️ JSON response saved to: {os.path.abspath(output_file)}")
                
                # Check if there were any processing issues
                if not any([response_data.get('successful_evaluations'), 
                          response_data.get('evaluation_summary', {}).get('evaluated_now_files')]):
                    print("\n⚠️  No evaluations were processed. Check the server logs for details.")
                    
            except ValueError:
                # If not JSON, save as text
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(response.text)
                print(f"\n📝 Text response saved to: {os.path.abspath(output_file)}")
                print("\n⚠️  The response was not in the expected DOCX format. Please check the API implementation.")
            
except requests.exceptions.RequestException as e:
    print(f"Request failed: {e}")
except FileNotFoundError as e:
    print(f"Error: {e}")
except Exception as e:
    print(f"An unexpected error occurred: {e}")