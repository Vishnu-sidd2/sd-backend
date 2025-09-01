import os
from io import BytesIO
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import io
from rest_framework.parsers import MultiPartParser, FormParser
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from docx import Document
from docx.shared import Inches
import textwrap
import matplotlib.pyplot as plt
import pandas as pd
import re
from datetime import datetime
from django.conf import settings
from urllib.parse import urljoin
import traceback
import requests
import uuid # Important: Ensure this is imported for UUID handling
from docx import Document as docxDocument 

#Gemini Models AI Helper
# from .text_ai_gemini_gemini_1_5_flash import OpenAIHelper
from .text_ai_gemini_gemini_2_5_flash import OpenAIHelper

#GPT Models AI Helper
# from .text_ai_4_o import OpenAIHelper
# from .text_ai_4_o_mini import OpenAIHelper

from decouple import config
import tempfile
import shutil

# Libraries for PDF and DOCX processing
import fitz # PyMuPDF
import docx # python-docx
import base64 # Needed to encode images for OpenAI
import numpy as np # For numerical data cleaning
import easyocr
from PIL import Image

# Import PDF cleaning functionality
from .pdf_cleaner import clean_handwritten_pdf

# EXCEL_FILE_PATH = r"C:\Project\SC_backend\Curriculum\CBSE_chapter_mapping--.xlsx"
# --- START Logging Setup ---
import logging

# Get an instance of a logger for this module
logger = logging.getLogger(__name__)

# Basic logging configuration (you would typically do this in your Django settings.py)
# This ensures logs are visible in the console if no other configuration is present.
# In a production Django setup, you'd define handlers and formatters in settings.py
# and typically not configure them directly in the view file.
# if not logger.handlers:
#     handler = logging.StreamHandler()
#     formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
#     handler.setFormatter(formatter)
#     logger.addHandler(handler)
#     logger.setLevel(logging.INFO) # Set the default logging level (e.g., DEBUG, INFO, WARNING, ERROR, CRITICAL)
# # --- END Logging Setup ---

EXCEL_FILE_PATH = r"C:\Project\SC_backend\Curriculum\CBSE_chaptermapping-redone.xlsx"

class AnswerSheetEvaluationView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "files", openapi.IN_FORM,
                description="Upload multiple combined question and answer sheets (JPG, PNG, PDF, DOCX). "
                            "Each file's name should contain the roll number (e.g., 'image_S001.png').",
                type=openapi.TYPE_ARRAY, required=True, collection_format='multi',
                items=openapi.Items(type=openapi.TYPE_FILE)
            ),
            openapi.Parameter(
                "school_name", openapi.IN_FORM,
                description="Name of the school (e.g., School Sunshine High School)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "academic_year", openapi.IN_FORM,
                description="Academic Year (e.g., 2025-2026)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "class", openapi.IN_FORM,
                description="Class (e.g., 5, 10, 12)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "exam_type", openapi.IN_FORM,
                description="Type of examination (e.g., Unit_test1, Finals)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "subject", openapi.IN_FORM,
                description="Subject of the examination (e.g., Math, Science)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "teacher_roll_number", openapi.IN_FORM,
                description="Roll number of the teacher (e.g., T001)",
                type=openapi.TYPE_STRING, required=True
            ),
        ],
        responses={
            200: openapi.Response("Successful evaluation", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'message': openapi.Schema(type=openapi.TYPE_STRING),
                    'successful_evaluations': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'roll_number': openapi.Schema(type=openapi.TYPE_STRING),
                                'analysis_result': openapi.Schema(type=openapi.TYPE_STRING),
                                'docx_file': openapi.Schema(type=openapi.TYPE_STRING),
                                'test_unique_id': openapi.Schema(type=openapi.TYPE_STRING),
                                'questions_inserted': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                            }
                        )
                    ),
                    'failed_evaluations': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'roll_number': openapi.Schema(type=openapi.TYPE_STRING),
                                'error': openapi.Schema(type=openapi.TYPE_STRING),
                            }
                        )
                    ),
                    'invalid_roll_numbers': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'file_name': openapi.Schema(type=openapi.TYPE_STRING),
                                'roll_number': openapi.Schema(type=openapi.TYPE_STRING),
                                'error': openapi.Schema(type=openapi.TYPE_STRING),
                            }
                        )
                    ),
                    'evaluation_summary': openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'does_not_exist_files': openapi.Schema(
                                type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                            'already_evaluated_files': openapi.Schema(
                                type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                            'evaluated_now_files': openapi.Schema(
                                type=openapi.TYPE_ARRAY,
                                items=openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'file_name': openapi.Schema(type=openapi.TYPE_STRING),
                                        'docx_link': openapi.Schema(type=openapi.TYPE_STRING),
                                        'roll_number': openapi.Schema(type=openapi.TYPE_STRING),
                                    }
                                )
                            ),
                            'failed_evaluations': openapi.Schema(
                                type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT))
                        }
                    )
                }
            )),
            400: openapi.Response("Bad Request", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={'error': openapi.Schema(type=openapi.TYPE_STRING)}
            )),
            500: openapi.Response("Internal Server Error", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={'error': openapi.Schema(type=openapi.TYPE_STRING)}
            )),
        },
    )
    def post(self, request):
        school_name = request.data.get("school_name")
        academic_year = request.data.get("academic_year")
        selected_class = request.data.get("class")
        selected_exam = request.data.get("exam_type")
        selected_subject = request.data.get("subject")
        teacher_roll_number = request.data.get("teacher_roll_number")

        logger.info(f'school_name:{school_name}')
        logger.info(f'academic_year:{academic_year}')
        logger.info(f'selected_class:{selected_class}')
        logger.info(f'selected_exam:{selected_exam}')
        logger.info(f'selected_subject:{selected_subject}')
        logger.info(f'teacher_roll_number:{teacher_roll_number}')

        if not all([school_name, academic_year, selected_class, selected_exam, selected_subject, teacher_roll_number]):
            return Response(
                {"error": "All required parameters (school_name, academic year, class, examination type, subject, teacher_roll_number) are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not request.FILES:
            return Response(
                {"error": "At least one file is required for evaluation."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        uploaded_files = request.FILES.getlist("files")

        successful_evaluations = []
        failed_evaluations = []
        invalid_roll_numbers = []
        
        does_not_exist_files = []
        already_evaluated_files = []
        evaluated_now_files = []

        SC_DB_URL = config('SC_DB_URL')
        if not SC_DB_URL:
            logger.critical("SC_DB_URL environment variable is not configured.")
            return Response(
                {"error": "Server configuration error: Database URL is not set."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        ai_helper = OpenAIHelper()
        logger.info(f'Uploaded_files:{[f.name for f in uploaded_files]}')

        for uploaded_file in uploaded_files:
            temp_file_path = None
            roll_number = None

            try:
                file_name_without_extension = os.path.splitext(uploaded_file.name)[0]
                file_name_without_extension_cleaned = file_name_without_extension.strip()
                roll_number_match = re.search(r'([a-zA-Z0-9]+)$', file_name_without_extension_cleaned)

                if roll_number_match:
                    roll_number = roll_number_match.group(1)
                else:
                    raise ValueError(f"Could not extract roll number from filename: {uploaded_file.name}")

                logger.info(f"\nProcessing file: {uploaded_file.name} for Roll Number: {roll_number}")

                # 1. Get section for the roll_number (make it optional)
                selected_section = 'A'  # Default section if DB is not available
                skip_db_check = request.data.get('skip_db_check', 'false').lower() == 'true'
                
                if not skip_db_check:
                    try:
                        get_section_url = urljoin(SC_DB_URL, "api/get-section-of-roll-number/")
                        section_payload = {
                            "target_school_db_name": "School_" + school_name.replace(" ", "_"),
                            "roll_number": roll_number,
                            "class": selected_class,
                        }
                        logger.info(f"Fetching section for roll number {roll_number} from {get_section_url}")
                        
                        section_response = requests.post(get_section_url, json=section_payload, timeout=10)
                        section_response.raise_for_status()
                        section_data = section_response.json()
                        
                        db_section = section_data.get('section')
                        if db_section:
                            selected_section = db_section
                            logger.info(f"Retrieved section for {roll_number}: {selected_section}")
                        else:
                            logger.warning(f"Section not found for {roll_number}, using default section {selected_section}")
                            
                    except Exception as e:
                        logger.warning(f"Failed to fetch section for {roll_number} from DB, using default section {selected_section}. Error: {str(e)}")
                else:
                    logger.info(f"Skipping DB check for {roll_number}, using default section {selected_section}")
                    
                logger.info(f"Using section for {roll_number}: {selected_section}")

                file_extension = uploaded_file.name.lower().split('.')[-1]

                if file_extension not in ["jpg", "jpeg", "png", "pdf", "docx"]:
                    failed_evaluations.append({
                        "roll_number": roll_number,
                        "error": f"Unsupported file type: .{file_extension}"
                    })
                    continue

                base_path = "media/temp/"
                os.makedirs(base_path, exist_ok=True)
                temp_file_path = os.path.join(base_path, uploaded_file.name)
                
                with open(temp_file_path, "wb") as f:
                    for chunk in uploaded_file.chunks():
                        f.write(chunk)

                logger.info(f"Temporary file saved at: {temp_file_path}")

                ai_input_data = {'image_buffers': [], 'text_content': ''}
                report_original_content = {'type': '', 'data': None}

                if file_extension in ["jpg", "jpeg", "png"]:
                    with open(temp_file_path, "rb") as image_file:
                        ai_input_data['image_buffers'].append(BytesIO(image_file.read()))
                    report_original_content = {'type': 'image', 'data': [temp_file_path]}
                elif file_extension == "pdf":
                    logger.info("Processing PDF file...")
                    if fitz:
                        image_buffers, extracted_text = self._process_pdf_to_images_and_text(temp_file_path)
                        ai_input_data['image_buffers'] = image_buffers
                        ai_input_data['text_content'] = extracted_text
                        report_original_content = {'type': 'pdf', 'data': image_buffers}
                        logger.info(f"PDF processed. Extracted text length: {len(extracted_text)}. Pages converted to images: {len(image_buffers)}")
                    else:
                        raise ImportError("PyMuPDF (fitz) is required for PDF processing but not installed.")
                elif file_extension == "docx":
                    logger.info("Processing DOCX file...")
                    if docxDocument:
                        extracted_text = self._process_docx_to_text(temp_file_path)
                        ai_input_data['text_content'] = extracted_text
                        report_original_content = {'type': 'text_with_latex', 'data': extracted_text}
                        logger.info(f"DOCX processed. Extracted text length: {len(extracted_text)}")
                    else:
                        raise ImportError("python-docx is required for DOCX processing but not installed.")

                if not (ai_input_data['image_buffers'] or ai_input_data['text_content']):
                    failed_evaluations.append({
                        "roll_number": roll_number,
                        "error": "Failed to process the uploaded file for AI analysis (no images or text extracted)."
                    })
                    continue

                target_school_db_name = "School_" + school_name.replace(" ", "_")
                test_name = selected_exam.lower()
                
                evaluation_check_endpoint = urljoin(SC_DB_URL, "api/student-evaluation/")
                evaluation_check_payload = {
                    "target_school_db_name": target_school_db_name,
                    "test_name": test_name,
                    "roll_number": roll_number,
                    "subject": selected_subject,
                    "class": selected_class,
                    "section": selected_section
                }
                logger.info(f"Checking evaluation status for {roll_number} from {evaluation_check_endpoint} with payload {evaluation_check_payload}")
                
                eval_check_response = requests.post(evaluation_check_endpoint, json=evaluation_check_payload, timeout=10)
                eval_check_response.raise_for_status()
                api_response_json = eval_check_response.json()
                logger.info("Evaluation API call successful:", api_response_json)

                api_status = api_response_json.get('status')
                student_info = api_response_json.get('student_info')
                api_status_name = student_info.get('name') if student_info else None
                
                if api_status == "evaluated":
                    successful_evaluations.append({
                        "roll_number": roll_number,
                        "message": "The evaluation is already done. Please check the report section."
                    })
                    already_evaluated_files.append(uploaded_file.name)
                    continue
                elif api_status == "does_not_exist":
                    invalid_roll_numbers.append({
                        "file_name": uploaded_file.name,
                        "roll_number": roll_number,
                        "error": "Student roll number is non-existent in the database for the given class/section."
                    })
                    does_not_exist_files.append(uploaded_file.name)
                    continue
                elif api_status == "needs_evaluation":
                    logger.info(f"Status for {roll_number} is 'needs_evaluation', proceeding with evaluation.")
                    
                    analysis_result = ai_helper.analyze_qna_single_file_ai(
                        content_data=ai_input_data
                    )
                    logger.info(f"AI analysis completed for {roll_number}.")

                    student_total_marks_from_ai = 0.0
                    overall_total_marks_from_ai = 0.0
                    teacher_focused_topics = ""

                    student_marks_match = re.search(r"Student Total Marks:\s*([0-9.]+)\s*/\s*([0-9.]+)", analysis_result)
                    if student_marks_match:
                        try:
                            student_total_marks_from_ai = float(student_marks_match.group(1).strip())
                            overall_total_marks_from_ai = float(student_marks_match.group(2).strip())
                            logger.debug(f"Extracted Student Total Marks: {student_total_marks_from_ai}, Overall Total Marks: {overall_total_marks_from_ai}")
                        except ValueError:
                            logger.warning("Could not parse student or overall total marks from AI. Defaulting to 0.")
                    elif re.search(r"Total Marks:\s*([0-9.]+)", analysis_result):
                        try:
                            overall_total_marks_from_ai = float(re.search(r"Total Marks:\s*([0-9.]+)", analysis_result).group(1).strip())
                            logger.debug(f"Extracted Overall Total Marks (fallback): {overall_total_marks_from_ai}")
                        except ValueError:
                            logger.warning("Could not parse Total Marks from AI output. Defaulting to 0.")
                            
                    teacher_focused_topics_match = re.search(r"TeacherFocusedTopics:\s*(.*?)(?:\n|$)", analysis_result)
                    if teacher_focused_topics_match:
                        teacher_focused_topics = teacher_focused_topics_match.group(1).strip()
                        logger.debug(f"Extracted TeacherFocusedTopics: {teacher_focused_topics}")

                    docx_filename, student_total_marks_for_report, overall_areas_of_improvement, overall_achievements, parsed_questions_with_marks = self._save_evaluation_report(
                        analysis_result, None, report_original_content, academic_year, selected_class,
                        selected_section, selected_exam, selected_subject
                    )
                    logger.info(f"Evaluation report generated for {roll_number} at {docx_filename}")

                    media_root = os.path.abspath(settings.MEDIA_ROOT)
                    docx_relative_path = os.path.relpath(docx_filename, media_root).replace("\\", "/")
                    media_base_url = f"http://{request.get_host().split(':')[0]}:8080{settings.MEDIA_URL}"
                    docx_url = urljoin(media_base_url, docx_relative_path)
                    logger.debug(f"Generated DOCX URL: {docx_url}")
                    
                    create_table_payload = {
                        "target_school_db_name": target_school_db_name,
                        "test_name": test_name,
                        "subject": selected_subject
                    }
                    create_table_url = urljoin(SC_DB_URL, "api/student-table-creation/")
                    logger.info(f"Calling create_table_url: {create_table_url} with payload: {create_table_payload}")
                    try:
                        create_table_response = requests.post(create_table_url, json=create_table_payload, timeout=10)
                        create_table_response.raise_for_status()
                        logger.info(f"Table creation successful: {create_table_response.json()}")
                    except requests.exceptions.Timeout:
                        logger.error("Error: student-table-creation/ request timed out.")
                    except requests.exceptions.RequestException as req_err:
                        logger.error(f"Error calling student-table-creation/: {req_err}")
                    except Exception as e:
                        logger.exception(f"Unexpected error during table creation: {e}")

                    insert_data_payload = {
                        "db_name": target_school_db_name,
                        "test_name": test_name,
                        "name": api_status_name,
                        "roll_number": roll_number,
                        "class": selected_class,
                        "section": selected_section,
                        "subject": selected_subject,
                        "academic_year": academic_year,
                        "total_marks": overall_total_marks_from_ai,
                        "student_marks": student_total_marks_from_ai,
                        "evaluation_report_link": docx_url,
                        "improvements": overall_areas_of_improvement,
                        "achievements": overall_achievements
                    }
                    
                    insert_data_url = urljoin(SC_DB_URL, "api/insert-test-data/")
                    logger.info(f"Calling insert_data_url: {insert_data_url} with payload: {insert_data_payload}")
                    
                    inserted_test_unique_id = None
                    questions_inserted_successfully = False

                    try:
                        insert_data_response = requests.post(insert_data_url, json=insert_data_payload, timeout=10)
                        insert_data_response.raise_for_status()
                        insert_response_json = insert_data_response.json()
                        logger.info(f"Insert test data successful: {insert_response_json}")
                        inserted_test_unique_id = insert_response_json.get('unique_id')

                        if inserted_test_unique_id and parsed_questions_with_marks:
                            insert_questions_url = urljoin(SC_DB_URL, "api/insert-test-questions/")
                            insert_questions_payload = {
                                "test_unique_id": inserted_test_unique_id,
                                "expected_total_marks": sum(q['marks'] for q in parsed_questions_with_marks),
                                "questions_data": parsed_questions_with_marks
                            }
                            logger.info(f"Calling insert_questions_url: {insert_questions_url} with payload (excluding full questions_data for brevity): {{'test_unique_id': '{inserted_test_unique_id}', 'expected_total_marks': {insert_questions_payload['expected_total_marks']}, 'num_questions': {len(parsed_questions_with_marks)}}}")
                            
                            questions_response = requests.post(insert_questions_url, json=insert_questions_payload, timeout=20)
                            questions_response.raise_for_status()
                            logger.info(f"Questions insertion successful: {questions_response.json()}")
                            questions_inserted_successfully = True
                        elif not parsed_questions_with_marks:
                            logger.warning(f"No questions parsed from AI output for {roll_number}, skipping questions insertion.")
                            questions_inserted_successfully = False
                        else:
                            logger.warning(f"No unique_id obtained for {roll_number}, skipping questions insertion.")
                            questions_inserted_successfully = False

                    except requests.exceptions.Timeout:
                        logger.error("Error: api/insert-test-data/ or api/insert-test-questions/ request timed out.")
                        failed_evaluations.append({
                            "roll_number": roll_number,
                            "error": "Database insert (main or questions) timed out. Data might be incomplete."
                        })
                        continue
                    except requests.exceptions.RequestException as req_err:
                        error_details = req_err.response.text if req_err.response else str(req_err)
                        logger.error(f"Error calling database insert/questions API: {error_details}")
                        failed_evaluations.append({
                            "roll_number": roll_number,
                            "error": f"Failed to insert test data or questions into DB: {error_details}"
                        })
                        continue
                    except Exception as e:
                        logger.exception(f"Unexpected error during data insertion: {e}")
                        failed_evaluations.append({
                            "roll_number": roll_number,
                            "error": f"Unexpected error during database operations: {str(e)}"
                        })
                        continue

                    if teacher_focused_topics:
                        teacher_topic_focus_url = urljoin(SC_DB_URL, "api/teacher-topic-focus-data/")
                        teacher_topic_payload = {
                            "school_name": school_name,
                            "subject": selected_subject,
                            "target_exam_date": datetime.now().strftime("%Y-%m-%d"),
                            "academic_year": academic_year,
                            "class": selected_class,
                            "exam_type": selected_exam,
                            "teacher_roll_number": teacher_roll_number,
                            "topics_to_be_focused": teacher_focused_topics
                        }
                        logger.info(f"Calling teacher_topic_focus_url: {teacher_topic_focus_url} with payload: {teacher_topic_payload}")
                        try:
                            topic_focus_response = requests.post(teacher_topic_focus_url, json=teacher_topic_payload, timeout=10)
                            topic_focus_response.raise_for_status()
                            logger.info(f"Teacher topic focus data insertion successful: {topic_focus_response.json()}")
                        except requests.exceptions.Timeout:
                            logger.error("Error: teacher-topic-focus-data/ request timed out.")
                        except requests.exceptions.RequestException as req_err:
                            logger.error(f"Error calling teacher-topic-focus-data/: {req_err}")
                        except Exception as e:
                            logger.exception(f"Unexpected error during teacher topic focus data insertion: {e}")

                    successful_evaluations.append({
                        "roll_number": roll_number,
                        "analysis_result": analysis_result,
                        "docx_file": docx_url,
                        "test_unique_id": inserted_test_unique_id,
                        "questions_inserted": questions_inserted_successfully,
                    })
                    evaluated_now_files.append({
                        'file_name': uploaded_file.name,
                        'docx_link': docx_url,
                        'roll_number': roll_number,
                    })

                else:
                    failed_evaluations.append({
                        "roll_number": roll_number,
                        "error": f"Unexpected status from evaluation API: {api_status}",
                        "details": api_response_json
                    })

            except requests.exceptions.RequestException as e:
                logger.error(f"Error communicating with external API for {uploaded_file.name}: {e}", exc_info=True)
                failed_evaluations.append({
                    "roll_number": roll_number if roll_number else uploaded_file.name,
                    "error": f"Error communicating with external API: {str(e)}"
                })
            except ValueError as e:
                logger.warning(f"File name or data processing error for {uploaded_file.name}: {e}", exc_info=True)
                invalid_roll_numbers.append({
                    "file_name": uploaded_file.name,
                    "roll_number": roll_number if roll_number else "N/A",
                    "error": f"File name or data processing error: {str(e)}"
                })
            except ImportError as e:
                logger.error(f"Required library for file processing is missing for {uploaded_file.name}: {e}", exc_info=True)
                failed_evaluations.append({
                    "roll_number": roll_number if roll_number else uploaded_file.name,
                    "error": f"Required library for file processing is missing: {str(e)}"
                })
            except Exception as e:
                logger.exception(f"Unexpected error processing {uploaded_file.name}: {e}")
                failed_evaluations.append({
                    "roll_number": roll_number if roll_number else uploaded_file.name,
                    "error": f"An internal server error occurred during processing: {str(e)}"
                })
            finally:
                if temp_file_path and os.path.exists(temp_file_path):
                    os.remove(temp_file_path)
                    logger.info(f"Cleaned up temporary file: {temp_file_path}")

        # Return DOCX file instead of JSON
        if successful_evaluations and successful_evaluations[0].get('docx_file'):
            docx_path = successful_evaluations[0]['docx_file']
            if os.path.exists(docx_path):
                with open(docx_path, 'rb') as f:
                    response = Response(f.read(), content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
                    response['Content-Disposition'] = f'attachment; filename="{os.path.basename(docx_path)}"'
                    return response
            else:
                return Response(
                    {"error": "DOCX file not found after generation"}, 
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

        # Fallback to JSON if no DOCX generated
        return Response({
            "error": "No DOCX file generated",
            "successful_evaluations": successful_evaluations,
            "failed_evaluations": failed_evaluations,
            "invalid_roll_numbers": invalid_roll_numbers,
            "evaluation_summary": {
                "does_not_exist_files": does_not_exist_files,
                "already_evaluated_files": already_evaluated_files,
                "evaluated_now_files": evaluated_now_files,
                "failed_evaluations": failed_evaluations
            },
        }, status=status.HTTP_400_BAD_REQUEST)

    def _process_pdf_to_images_and_text(self, pdf_path):
        if not fitz:
            raise ImportError("PyMuPDF (fitz) is required for PDF processing but not installed.")
        image_buffers = []
        extracted_text = ""
        try:
            doc = fitz.open(pdf_path)
            for page_num in range(doc.page_count):
                page = doc.load_page(page_num)
                pix = page.get_pixmap()
                img_data = pix.pil_tobytes(format="png")
                img_buffer = BytesIO(img_data)
                img_buffer.seek(0)
                image_buffers.append(img_buffer)
                extracted_text += page.get_text() + "\n"
            doc.close()
        except Exception as e:
            logger.exception(f"Error processing PDF: {e}")
            raise
        return image_buffers, extracted_text

    def _process_docx_to_text(self, docx_path):
        if not docxDocument:
            raise ImportError("python-docx is required for DOCX processing but not installed.")
        full_text = []
        try:
            doc = docxDocument(docx_path)
            for para in doc.paragraphs:
                full_text.append(para.text)
        except Exception as e:
            logger.exception(f"Error processing DOCX: {e}")
            raise
        return "\n".join(full_text)

    def _save_evaluation_report(self, text, question_content_representation, original_answer_content_representation, academic_year, selected_class, selected_section, selected_exam, selected_subject):
        logger.info("Saving evaluation report.")
        if not docxDocument:
            logger.error("python-docx library not available. Cannot save DOCX report.")
            raise ImportError("python-docx is required for saving evaluation reports.")

        base_path = os.path.join(settings.MEDIA_ROOT, "evaluation_reports/")
        os.makedirs(base_path, exist_ok=True)
        logger.debug(f"Report directory ensured at: {base_path}")

        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        docx_filename = os.path.join(base_path, f"{timestamp}_{selected_subject}_evaluation_report.docx")

        doc = docxDocument()
        student_overall_score_for_report = 0.0
        overall_areas_of_improvement = ""
        overall_achievements = ""
        parsed_questions_with_marks = []

        try:
            doc.add_heading("Quiz Evaluation Report", level=0)
            doc.add_paragraph(f"Academic Year: {academic_year}")
            doc.add_paragraph(f"Class: {selected_class}")
            doc.add_paragraph(f"Section: {selected_section}")
            doc.add_paragraph(f"Examination: {selected_exam}")
            doc.add_paragraph(f"Subject: {selected_subject}")
            doc.add_paragraph(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            doc.add_page_break()

            doc.add_heading("Answer Evaluation Report", level=1)
            logger.debug("Initial report header and metadata added.")

        except Exception as e:
            logger.exception(f"Error adding initial content to DOCX: {e}")
            raise

        try:
            overall_areas_of_improvement, overall_achievements = self.extract_overall_summary(text)
            logger.debug("Overall summary extracted from AI analysis.")

            student_total_marks_pattern = r"Student Total Marks:\s*([0-9.]+)\s*/\s*([0-9.]+)"
            total_marks_pattern = r"Total Marks:\s*([0-9.]+)"

            student_total_match = re.search(student_total_marks_pattern, text)
            overall_total_match = re.search(total_marks_pattern, text)

            extracted_student_score = 0.0
            extracted_max_score = 0.0

            if student_total_match:
                try:
                    extracted_student_score = float(student_total_match.group(1).strip())
                    extracted_max_score = float(student_total_match.group(2).strip())
                    logger.debug(f"Extracted Student Total Marks: {extracted_student_score}, Overall Total Marks: {extracted_max_score}")
                except ValueError:
                    logger.warning("Could not parse student or overall total marks from AI. Defaulting to 0.")
            elif overall_total_match:
                try:
                    extracted_max_score = float(overall_total_match.group(1).strip())
                    logger.debug(f"Extracted Overall Total Marks (fallback): {extracted_max_score}")
                except ValueError:
                    logger.warning("Could not parse Total Marks from AI output. Defaulting to 0.")
            
            doc.add_heading("Overall Test Score:", level=2)
            if extracted_max_score > 0:
                doc.add_paragraph(f"Student Scored: {extracted_student_score} / {extracted_max_score}")
            else:
                doc.add_paragraph(f"Student Scored: {extracted_student_score}")
            
            student_overall_score_for_report = extracted_student_score

            cleaned_text_for_questions = text
            cleaned_text_for_questions = re.sub(r"Overall Achievements:.*", "", cleaned_text_for_questions, flags=re.DOTALL)
            cleaned_text_for_questions = re.sub(r"Overall Areas of Improvement:.*", "", cleaned_text_for_questions, flags=re.DOTALL)
            cleaned_text_for_questions = re.sub(r"Student Total Marks:.*", "", cleaned_text_for_questions, flags=re.DOTALL)
            cleaned_text_for_questions = re.sub(r"Total Marks:.*", "", cleaned_text_for_questions, flags=re.DOTALL)
            cleaned_text_for_questions = re.sub(r"TeacherFocusedTopics:.*", "", cleaned_text_for_questions, flags=re.DOTALL)

            parsed_question_blocks = []
            first_question_match = re.search(r"Question\s+\d+[a-zA-Z]*:", cleaned_text_for_questions)
            
            if first_question_match:
                content_after_preamble = cleaned_text_for_questions[first_question_match.start():]
                matches = list(re.finditer(r"(Question\s+\d+[a-zA-Z]*:)", content_after_preamble))
                
                for i, match in enumerate(matches):
                    question_header = match.group(0)
                    start_index = match.end()
                    
                    if i + 1 < len(matches):
                        end_index = matches[i+1].start()
                    else:
                        end_index = len(content_after_preamble)
                    
                    question_body = content_after_preamble[start_index:end_index].strip()
                    parsed_question_blocks.append(question_header + "\n" + question_body)
            else:
                logger.warning("No question blocks found in the text after cleaning.")

            logger.debug(f"Parsed question content blocks count: {len(parsed_question_blocks)}")

        except Exception as e:
            logger.exception(f"Error splitting GPT response or extracting overall summary/total marks: {e}")
            raise

        # Process each question block
        for idx, q_block in enumerate(parsed_question_blocks, 1):
            try:
                logger.info(f"Processing Question {idx}")
                doc.add_page_break()
                doc.add_heading(f"Question {idx}", level=2)
                
                # Parse the question block
                steps, feedback, score_str, score_explanation, original_question_content, student_answer_text, ai_answer_text, question_total_marks_for_db = self.parse_gpt_output_per_question(q_block)

                # Initialize marks
                student_obtained_marks_for_question = 0.0

                # Parse score if available
                if score_str:
                    try:
                        score_parts = score_str.split('/')
                        if len(score_parts) == 2:
                            student_obtained_marks_for_question = float(score_parts[0].strip())
                        elif len(score_parts) == 1:
                            student_obtained_marks_for_question = float(score_parts[0].strip())
                    except ValueError:
                        logger.warning(f"Could not parse student obtained score '{score_str}' for question {idx}. Setting student obtained marks to 0.")
                        student_obtained_marks_for_question = 0.0

                # Add to parsed questions if all required data is present
                if all([original_question_content, question_total_marks_for_db is not None, 
                       student_answer_text is not None, ai_answer_text is not None]):
                    parsed_questions_with_marks.append({
                        "question_text": original_question_content,
                        "marks": question_total_marks_for_db,
                        "teachers_marks": student_obtained_marks_for_question,
                        "student_answer": student_answer_text,
                        "ai_answer": ai_answer_text,
                        "question_marks": student_obtained_marks_for_question
                    })
                    logger.debug(f"Question {idx} data prepared for DB insertion.")
                else:
                    logger.warning(f"Skipping question {idx} for DB insertion due to missing required data: "
                                f"question_text={bool(original_question_content)}, "
                                f"marks={bool(question_total_marks_for_db is not None)}, "
                                f"student_answer={bool(student_answer_text)}, "
                                f"ai_answer={bool(ai_answer_text)}")
            except Exception as e:
                logger.exception(f"Error processing question {idx}: {e}")
                continue

        # Log if no question blocks were found
        if not parsed_question_blocks:
            logger.warning("No question blocks found in the text after cleaning.")

        logger.debug(f"Parsed question content blocks count: {len(parsed_question_blocks)}")

        diagrams_dir = os.path.join(settings.MEDIA_ROOT, "diagrams")

        for i, (question_header, question_body) in enumerate(parsed_question_blocks, 1):
            try:
                logger.info(f"Processing Question {i}")
                doc.add_page_break()
                question_heading = doc.add_heading(f"Question {i}", level=2)
                question_heading.alignment = WD_ALIGN_PARAGRAPH.LEFT
            
            # Parse the question block
                steps, feedback, score_str, score_explanation, original_question_content, student_answer_text, ai_answer_text, question_total_marks_for_db = self.parse_gpt_output_per_question(question_body)

            # Initialize marks
                student_obtained_marks_for_question = 0.0

            # Parse score if available
                if score_str:
                    try:
                        score_parts = score_str.split('/')
                        if len(score_parts) == 2:
                            student_obtained_marks_for_question = float(score_parts[0].strip())
                            extracted_max_score = float(score_parts[1].strip())
                        elif len(score_parts) == 1:
                            student_obtained_marks_for_question = float(score_parts[0].strip())
                    except ValueError:
                        logger.warning(f"Could not parse student obtained score '{score_str}' for question {i}. Setting student obtained marks to 0.")
                        student_obtained_marks_for_question = 0.0

                # Add to parsed questions if all required data is present
                if all([original_question_content, question_total_marks_for_db is not None, 
                           student_answer_text is not None, ai_answer_text is not None]):
                           
                    parsed_questions_with_marks.append({
                        "question_text": original_question_content,
                        "marks": question_total_marks_for_db,
                        "teachers_marks": student_obtained_marks_for_question,
                        "student_answer": student_answer_text,
                        "ai_answer": ai_answer_text,
                        "question_marks": student_obtained_marks_for_question
                    })
                    logger.debug(f"Question {i} data prepared for DB insertion.")
                else:
                    logger.warning(f"Skipping question {i} for DB insertion due to missing required data: "
                                    f"question_text={bool(original_question_content)}, "
                                    f"marks={bool(question_total_marks_for_db is not None)}, "
                                    f"student_answer={bool(student_answer_text)}, "
                                    f"ai_answer={bool(ai_answer_text)}")

                    question_match = re.search(r"Original Question:(.*?)(?=Correct answer:)", question_body, re.DOTALL)
                    correct_answer_match = re.search(r"Correct answer:(.*?)(?=Student Answer:)", question_body, re.DOTALL)
                    student_answer_match = re.search(r"Student Answer:(.*?)(?=Score:)", question_body, re.DOTALL)
                    score_match = re.search(r"Score:\s*(\d+)\s*/\s*(\d+)", question_body)
                    feedback_match = re.search(r"Feedback:(.*?)(?=Overall Areas of Improvement:|Overall Achievements:|$)", question_body, re.DOTALL)

                    if question_match:
                        question_text = question_match.group(1).strip()
                        doc.add_paragraph("Original Question:", style='Heading 3')
                        
                        if '[DIAGRAM]' in question_text:
                            diagram_match = re.search(r'\[DIAGRAM:(.*?)\]', question_text)
                            if diagram_match:
                                diagram_filename = diagram_match.group(1).strip()
                                diagram_path = os.path.join(diagrams_dir, diagram_filename)
                                if os.path.exists(diagram_path):
                                    try:
                                        doc.add_paragraph("Question Diagram:")
                                        doc.add_picture(diagram_path, width=Inches(4.5))
                                        doc.add_paragraph()  # Add space after diagram
                                    except Exception as e:
                                        logger.error(f"Error adding question diagram: {e}")
                        question_text = re.sub(r'\[DIAGRAM:.*?\]', '', question_text)
                        
                        self.render_math_content([question_text], doc=doc)
                    
                    if correct_answer_match:
                        correct_answer = correct_answer_match.group(1).strip()
                        doc.add_paragraph("Correct Answer:", style='Heading 3')
                        
                        if '[DIAGRAM]' in correct_answer:
                            diagram_match = re.search(r'\[DIAGRAM:(.*?)\]', correct_answer)
                            if diagram_match:
                                diagram_filename = diagram_match.group(1).strip()
                                diagram_path = os.path.join(diagrams_dir, diagram_filename)
                                if os.path.exists(diagram_path):
                                    try:
                                        doc.add_paragraph("Correct Answer Diagram:")
                                        doc.add_picture(diagram_path, width=Inches(4.5))
                                        doc.add_paragraph()
                                    except Exception as e:
                                        logger.error(f"Error adding correct answer diagram: {e}")
                        correct_answer = re.sub(r'\[DIAGRAM:.*?\]', '', correct_answer)
                
                self.render_math_content([correct_answer], doc=doc)
            
                if student_answer_match:
                    student_answer = student_answer_match.group(1).strip()
                    doc.add_paragraph("Student Answer:", style='Heading 3')
                
                    if '[DIAGRAM]' in student_answer:
                        diagram_match = re.search(r'\[DIAGRAM:(.*?)\]', student_answer)
                        if diagram_match:
                            diagram_filename = diagram_match.group(1).strip()
                            diagram_path = os.path.join(diagrams_dir, diagram_filename)
                            if os.path.exists(diagram_path):
                                try:
                                    doc.add_paragraph("Student's Diagram:")
                                    doc.add_picture(diagram_path, width=Inches(4.5))
                                    doc.add_paragraph()
                                except Exception as e:
                                    logger.error(f"Error adding student diagram: {e}")
                    student_answer = re.sub(r'\[DIAGRAM:.*?\]', '', student_answer)
                
                    self.render_math_content([student_answer], doc=doc)
            
                if score_match:
                    score_obtained = int(score_match.group(1))
                    max_score = int(score_match.group(2))
                
                    score_para = doc.add_paragraph()
                    score_para.add_run("Score: ").bold = True
                    score_para.add_run(f"{score_obtained}/{max_score}")
                
                    parsed_questions_with_marks.append({
                        'question': question_header,
                        'score': score_obtained,
                        'max_score': max_score
                    })
            
                if feedback_match:
                    feedback = feedback_match.group(1).strip()
                    feedback_para = doc.add_paragraph()
                    feedback_para.add_run("Feedback:").bold = True
                    feedback_para = doc.add_paragraph(feedback)
                    feedback_para.paragraph_format.space_after = Pt(12)  # Add space after feedback
            
                doc.add_paragraph("-" * 100)  # Separator line
                doc.add_paragraph()  # Extra space
            
            except Exception as e:
                logger.exception(f"Error processing question {i}: {e}")
                error_para = doc.add_paragraph()
                error_para.add_run(f"Error processing question {i}:").bold = True
                error_para.add_run(f" {str(e)}")
                doc.add_paragraph()  # Add space after error
                continue

        try:
            doc.add_page_break()
            doc.add_heading("Original User Answer Sheet", level=1)
        
            content_type = original_answer_content_representation['type']
            content_data = original_answer_content_representation['data']

            if content_type == "image":
                if content_data and os.path.exists(content_data[0]):
                    doc.add_picture(content_data[0], width=Inches(4.5))
                else:
                    doc.add_paragraph("Original answer image not found.")
            elif content_type == "pdf":
                if content_data:
                    doc.add_paragraph("Original PDF Pages (Answer Sheet):")
                    for i, img_buffer in enumerate(content_data):
                        img_buffer.seek(0)  
                        doc.add_picture(img_buffer, width=Inches(4.5))
                        doc.add_paragraph(f"Page {i+1}")
                        doc.add_paragraph("")
                else:
                    doc.add_paragraph("Original PDF content (Answer Sheet) could not be displayed.")
            elif content_type == "text_with_latex":
                if content_data:
                    doc.add_paragraph("Original DOCX Content (Answer Sheet):")
                    doc.add_paragraph(content_data)
                else:
                    doc.add_paragraph("Original DOCX content (Answer Sheet) could not be displayed.")
            doc.add_paragraph("")

        except Exception as e:
            logger.exception(f"Error adding original answer sheet content: {e}")
            doc.add_paragraph(f"Error displaying original answer sheet: {str(e)}")
        
        if question_content_representation:
            try:
                doc.add_page_break()
                doc.add_heading("Original Question Paper", level=1)
                
                content_type = question_content_representation['type']
                content_data = question_content_representation['data']
               
                if content_type == "image":
                    if content_data and os.path.exists(content_data[0]):
                        doc.add_picture(content_data[0], width=Inches(4.5))
                    else:
                        doc.add_paragraph("Original answer image not found.")
                elif content_type == "pdf":
                    if content_data:
                        doc.add_paragraph("Original PDF Pages (Answer Sheet):")
                        for i, img_buffer in enumerate(content_data):
                            img_buffer.seek(0)  
                            doc.add_picture(img_buffer, width=Inches(4.5))
                            doc.add_paragraph(f"Page {i+1}")
                        doc.add_paragraph("")
                    else:
                        doc.add_paragraph("Original PDF content (Answer Sheet) could not be displayed.")
                elif content_type == "text_with_latex":
                    if content_data:
                        doc.add_paragraph("Original DOCX Content (Answer Sheet):")
                        doc.add_paragraph(content_data)
                    else:
                        doc.add_paragraph("Original DOCX content (Answer Sheet) could not be displayed.")
                doc.add_paragraph("")

            except Exception as e:
                logger.exception(f"Error adding original answer sheet content: {e}")
                doc.add_paragraph(f"Error displaying original answer sheet: {str(e)}")
            
        if question_content_representation:
            try:
                doc.add_page_break()
                doc.add_heading("Original Question Paper", level=1)
                
                content_type = question_content_representation['type']
                content_data = question_content_representation['data']

                if content_type == "image":
                    if content_data and os.path.exists(content_data[0]):
                        doc.add_picture(content_data[0], width=Inches(4.5))
                    else:
                        doc.add_paragraph("Original question image not found.")
                elif content_type == "pdf":
                    if content_data:
                        doc.add_paragraph("Original PDF Pages (Question Paper):")
                        for i, img_buffer in enumerate(content_data):
                            img_buffer.seek(0)  
                            doc.add_picture(img_buffer, width=Inches(4.5))
                            doc.add_paragraph(f"Page {i+1}")
                            doc.add_paragraph("")
                    else:
                        doc.add_paragraph("Original PDF content (Question Paper) could not be displayed.")
                elif content_type == "text_with_latex":
                    if content_data:
                        doc.add_paragraph("Original DOCX Content (Question Paper):")
                        doc.add_paragraph(content_data)
                    else:
                        doc.add_paragraph("Original DOCX content (Question Paper) could not be displayed.")
                doc.add_paragraph("")

            except Exception as e:
                logger.exception(f"Error adding original question paper content: {e}")
                doc.add_paragraph(f"Error displaying original question paper: {str(e)}")


        try:
            doc.add_page_break()
            doc.add_heading("Overall Summary", level=1)

            if overall_areas_of_improvement:
                doc.add_heading("Areas of Improvement:", level=2)
                doc.add_paragraph(overall_areas_of_improvement)
            else:
                doc.add_paragraph("No specific areas of improvement identified.")

            if overall_achievements:
                doc.add_heading("Achievements:", level=2)
                doc.add_paragraph(overall_achievements)
            else:
                doc.add_paragraph("No specific achievements noted.")

            doc.save(docx_filename)
            logger.info(f"DOCX file saved to: {docx_filename}")
            
            return docx_filename, student_overall_score_for_report, overall_areas_of_improvement, overall_achievements, parsed_questions_with_marks
            
        except Exception as e:
            logger.exception(f"Error saving DOCX file or adding overall summary/original content: {e}")
            raise

    def parse_gpt_output_per_question(self, text):
        logger.debug("Parsing GPT output per question.")
        steps = []
        feedback = ""
        score = ""
        score_explanation = ""
        original_question_content = ""
        student_answer_text = ""
        ai_answer_text = ""
        question_total_marks_from_text = 0

        next_per_question_section_headers_pattern = r"(?:Student's Answer:|Correct answer:|Score:|Score Explanation:|Feedback:|each_question_marks\s*:)"
        global_or_next_question_terminators = r"(?:Question\s+\d+[a-zA-Z]*:|Total Marks:|Student Total Marks:|Overall Achievements:|Overall Areas of Improvement:|TeacherFocusedTopics:|$)"
        any_section_terminator_pattern = next_per_question_section_headers_pattern + r"|" + global_or_next_question_terminators

        # Extract original question content, preserving diagram placeholders
        original_question_match = re.search(r"Original Question:(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if original_question_match:
            original_question_content = original_question_match.group(1).strip()
            logger.debug("Original question content extracted.")
        
        # Extract question marks if available
        each_question_marks_match = re.search(r"each_question_marks\s*:\s*([0-9.]+)", text)
        if each_question_marks_match:
            try:
                question_total_marks_from_text = float(each_question_marks_match.group(1).strip())
                logger.debug(f"Extracted each_question_marks: {question_total_marks_from_text}")
            except ValueError:
                logger.warning("Could not parse each_question_marks. Defaulting to 0.")
                question_total_marks_from_text = 0

        # Extract student's answer, preserving diagram placeholders
        student_answer_match = re.search(r"Student(?:'s)? Answer:\s*(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL | re.IGNORECASE)
        if student_answer_match:
            student_answer_text = student_answer_match.group(1).strip()
            logger.debug("Student's answer extracted.")

        # Extract correct answer/solution, preserving diagram placeholders
        solution_match = re.search(r"(?:Correct answer|Solution):(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL | re.IGNORECASE)
        if solution_match:
            solution_text = solution_match.group(1).strip()
            ai_answer_text = solution_text
            logger.debug("Correct answer/solution extracted.")

            parts = re.split(r"(\$[\s\S]*?\$|\$\$[\s\S]*?\$\$)", solution_text, flags=re.DOTALL)
            i = 0
            while i < len(parts):
                explanation = parts[i].strip()
                equation = parts[i + 1].strip() if i + 1 < len(parts) else ""
                
                if equation.startswith('$$') and equation.endswith('$$'):
                    equation = equation[2:-2].strip()

                if explanation or equation:
                    steps.append((explanation, equation))
                i += 2
            logger.debug(f"Solution steps parsed: {len(steps)} steps.")

        score_match = re.search(r"Score:\s*([0-9.]+)(?:\s*/\s*[0-9.]+)?(?:\\s*points)?", text)
        if score_match:
            score = score_match.group(1).replace('points', '').strip()
            logger.debug(f"Score extracted: {score}")
            
        score_explanation_match = re.search(r"Score Explanation:(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if score_explanation_match:
            score_explanation = score_explanation_match.group(1).strip()
            logger.debug("Score explanation extracted.")
        elif 'Score Explanation:' in text:
            se_idx = text.find('Score Explanation:')
            if se_idx != -1:
                end_indices_for_se = [m.start() for m in re.finditer(any_section_terminator_pattern, text[se_idx:])]
                end_idx_se_content = min(end_indices_for_se) + se_idx if end_indices_for_se else len(text)
                score_explanation = text[se_idx + len('Score Explanation:'):end_idx_se_content].strip()
                logger.debug("Score explanation (fallback) extracted.")

        feedback_match = re.search(r"Feedback:(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if feedback_match:
            feedback = feedback_match.group(1).strip()
            logger.debug("Feedback extracted.")
        elif 'Feedback:' in text:
            fb_idx = text.find('Feedback:')
            if fb_idx != -1:
                end_indices_for_fb = [m.start() for m in re.finditer(any_section_terminator_pattern, text[fb_idx:])]
                end_idx_fb_content = min(end_indices_for_fb) + fb_idx if end_indices_for_fb else len(text)
                feedback = text[fb_idx + len('Feedback:'):end_idx_fb_content].strip()
                logger.debug("Feedback (fallback) extracted.")

        logger.debug(f'score_explanation:\n{score_explanation}')
        logger.debug(f'feedback:\n{feedback}')

        return steps, feedback, score, score_explanation, original_question_content, student_answer_text, ai_answer_text, question_total_marks_from_text

    def extract_overall_summary(self, full_gpt_text):
        logger.debug("Extracting overall summary.")
        areas_of_improvement = ""
        achievements = ""

        achievements_pattern = r"(?:Overall\s+Achievements|Achievments):\s*(.*?)(?=(?:Overall\s+Areas\s+of\s+Improvement|Areas\s+of\s+Improvement|Question\s+\d+|Total\s+Marks\s+Obtained|Score:|TeacherFocusedTopics:|$))"
        aoi_pattern = r"(?:Overall\s+Areas\s+of\s+Improvement|Areas\s+of\s+Improvement):\s*(.*?)(?=(?:Overall\s+Achievements|Achievments|Question\s+\d+|Total\s+Marks\s+Obtained|Score:|TeacherFocusedTopics:|$))"

        achievements_match = re.search(achievements_pattern, full_gpt_text, re.DOTALL | re.IGNORECASE)
        if achievements_match:
            achievements = achievements_match.group(1).strip()
            temp_text_for_aoi = full_gpt_text[:achievements_match.start()] + full_gpt_text[achievements_match.end():]
            logger.debug("Achievements extracted.")
        else:
            temp_text_for_aoi = full_gpt_text
            logger.debug("No achievements found.")

        aoi_match = re.search(aoi_pattern, temp_text_for_aoi, re.DOTALL | re.IGNORECASE)
        if aoi_match:
            areas_of_improvement = aoi_match.group(1).strip()
            logger.debug("Areas of improvement extracted.")
        else:
            logger.debug("No areas of improvement found.")

        return areas_of_improvement, achievements

    def render_math_content(self, content_parts, title="Evaluation Content"):
        logger.debug(f"Rendering content for '{title}'.")
        if not plt or not textwrap:
            logger.warning("Matplotlib or textwrap not available. Skipping content rendering.")
            return None

        # Check if this is a diagram placeholder
        if len(content_parts) == 1 and len(content_parts[0]) == 2:
            label, content_text = content_parts[0]
            diagram_match = re.search(r'\[DIAGRAM:(.*?)\]', content_text, re.IGNORECASE)
            if diagram_match:
                logger.debug(f"Found diagram placeholder in content: {content_text}")
                # Return None to indicate this is a diagram that should be handled separately
                return None

        plt.switch_backend('Agg')
        fig, ax = plt.subplots(figsize=(12, 8))
        ax.axis('off')

        y_position = 1
        line_height = 0.08
        margin = 0.05

        ax.set_title(title, fontsize=14, pad=30)
        y_position -= line_height * 2

        for label, content_text in content_parts:
            if y_position < 0:
                logger.warning(f"Content for '{title}' truncated due to space constraints.")
                break

            if label:
                ax.text(margin, y_position, label,
                        fontsize=11, verticalalignment='top', wrap=True, fontweight='bold',
                        transform=ax.transAxes)
                y_position -= line_height * 1.5

            if content_text:
                # Handle diagram placeholders in the content
                content_segments = re.split(r'(\[DIAGRAM:.*?\])', content_text, flags=re.IGNORECASE | re.DOTALL)
                
                for segment in content_segments:
                    if not segment.strip():
                        continue
                        
                    # Check if this segment is a diagram placeholder
                    diagram_match = re.match(r'\[DIAGRAM:(.*?)\]', segment, re.IGNORECASE)
                    if diagram_match:
                        logger.debug(f"Found diagram reference in segment: {segment}")
                        # Skip diagram placeholders in the rendered text
                        continue
                        
                    # Handle regular text and math content
                    parts = re.split(r'(\$[\s\S]*?\$|\$\$[\s\S]*?\$\$)', segment, flags=re.DOTALL)
                    
                    current_x_position = margin
                    
                    for part in parts:
                        if not part.strip():
                            continue

                        # Handle math content
                        if part.startswith('$') and part.endswith('$'):
                            wrapped_text = textwrap.fill(part, width=70)
                            ax.text(current_x_position, y_position, wrapped_text,
                                    fontsize=12, verticalalignment='top', wrap=True,
                                    transform=ax.transAxes)
                            y_position -= line_height * (wrapped_text.count('\n') + 1.5)
                            current_x_position = margin
                        else:
                            # Handle regular text
                            wrapped_text = textwrap.fill(part, width=70)
                            lines = wrapped_text.split('\n')
                            for line in lines:
                                if current_x_position + (len(line) * 0.007) > 1 - margin * 2:
                                    y_position -= line_height * 1.5
                                    current_x_position = margin
                                
                                ax.text(current_x_position, y_position, line,
                                        fontsize=12, verticalalignment='top', transform=ax.transAxes)
                                current_x_position += (len(line) * 0.007)
                            y_position -= line_height * (len(lines) - 1)
                            if current_x_position > margin:
                                y_position -= line_height * 1.5
                            current_x_position = margin
        
        y_position -= line_height * 2

        buffer = BytesIO()
        fig.savefig(buffer, format='png', bbox_inches='tight', pad_inches=0.2, dpi=200, transparent=True)
        plt.close(fig)
        buffer.seek(0)
        logger.debug(f"Content for '{title}' rendered to PNG buffer.")
        return buffer
        
    def _process_pdf_to_images_and_text(self, pdf_path, is_handwritten=False):
        """
        Process a PDF file to extract both text and images.
        
        Args:
            pdf_path (str): Path to the PDF file
            is_handwritten (bool): Whether to preprocess for handwritten content
            
        Returns:
            dict: Dictionary containing 'text' and 'images' keys
        """
        try:
            # Create a temporary directory for processing
            temp_dir = tempfile.mkdtemp()
            
            try:
                # Clean the PDF if it contains handwritten content
                if is_handwritten:
                    cleaned_pdf = os.path.join(temp_dir, "cleaned.pdf")
                    clean_handwritten_pdf(
                        input_pdf=pdf_path,
                        output_pdf=cleaned_pdf,
                        dpi=300,
                        mode='minimal'  # Use minimal processing for better handwriting preservation
                    )
                    pdf_to_process = cleaned_pdf
                else:
                    pdf_to_process = pdf_path
                
                # Process the (cleaned) PDF
                doc = fitz.open(pdf_to_process)
                text = ""
                images = []
                
                for page_num in range(len(doc)):
                    page = doc.load_page(page_num)
                    # Extract text
                    page_text = page.get_text()
                    
                    # If text extraction returns very little content, it might be handwritten
                    if len(page_text.strip()) < 100:  # Threshold for detecting potential handwritten content
                        logger.info("Detected potential handwritten content, enabling OCR processing")
                        return self._process_pdf_to_images_and_text(pdf_path, is_handwritten=True)
                        
                    text += page_text + "\n\n"
                    
                    # Extract images
                    image_list = page.get_images(full=True)
                    for img_index, img in enumerate(image_list):
                        xref = img[0]
                        base_image = doc.extract_image(xref)
                        image_bytes = base_image["image"]
                        images.append(image_bytes)
                
                return {"text": text.strip(), "images": images}
                
            finally:
                # Clean up temporary directory
                shutil.rmtree(temp_dir, ignore_errors=True)
                
        except Exception as e:
            logger.error(f"Error processing PDF: {str(e)}")
            raise

    def _process_handwritten_pdf(self, pdf_path):
        """
        Process a handwritten PDF using OCR to extract text.
        
        Args:
            pdf_path: Path to the PDF file
        
        Returns:
            str: Extracted text from the handwritten PDF
        """
        try:
            # Initialize the OCR reader
            reader = easyocr.Reader(['en'])
            
            # Open the PDF and convert to images
            doc = fitz.open(pdf_path)
            full_text = []
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                pix = page.get_pixmap()
                
                # Convert to PIL Image
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                
                # Use EasyOCR to extract text
                result = reader.readtext(np.array(img), detail=0)
                page_text = ' '.join(result)
                full_text.append(page_text)
            
            return '\n\n'.join(full_text)
        
        except Exception as e:
            logger.error(f"Error processing handwritten PDF: {str(e)}")
            raise

class AnswerWithQuestionEvaluationView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "question_file", openapi.IN_FORM,
                description="Upload a single question paper (PDF, JPG, PNG, DOCX). Required if 'question_paper_link' is not provided.",
                type=openapi.TYPE_FILE, required=False
            ),
            openapi.Parameter(
                "question_paper_link", openapi.IN_FORM,
                description="URL/path to a previously generated question paper. Required if 'question_file' is not uploaded.",
                type=openapi.TYPE_STRING, required=False
            ),
            openapi.Parameter(
                "files", openapi.IN_FORM,
                description="Upload multiple answer sheets (JPG, PNG, PDF, DOCX). "
                            "Each file's name should contain the student's roll number (e.g., 'S001.png').",
                type=openapi.TYPE_ARRAY, required=True, collection_format='multi',
                items=openapi.Items(type=openapi.TYPE_FILE)
            ),
            openapi.Parameter(
                "school_name", openapi.IN_FORM,
                description="Name of the school (e.g., School Sunshine High School)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "academic_year", openapi.IN_FORM,
                description="Academic Year (e.g., 2025-2026)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "class", openapi.IN_FORM,
                description="Class (e.g., 5, 10, 12)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "exam_type", openapi.IN_FORM,
                description="Type of examination (e.g., Unit_test1, Finals)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "subject", openapi.IN_FORM,
                description="Subject of the examination (e.g., Math, Science)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "teacher_roll_number", openapi.IN_FORM,
                description="Roll number of the teacher (e.g., T001)",
                type=openapi.TYPE_STRING, required=True
            ),
        ],
        responses={
            200: openapi.Response("Successful evaluation", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'message': openapi.Schema(type=openapi.TYPE_STRING),
                    'successful_evaluations': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'roll_number': openapi.Schema(type=openapi.TYPE_STRING),
                                'analysis_result': openapi.Schema(type=openapi.TYPE_STRING),
                                'docx_file': openapi.Schema(type=openapi.TYPE_STRING),
                                'test_unique_id': openapi.Schema(type=openapi.TYPE_STRING),
                                'questions_inserted': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                            }
                        )
                    ),
                    'failed_evaluations': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'roll_number': openapi.Schema(type=openapi.TYPE_STRING),
                                'error': openapi.Schema(type=openapi.TYPE_STRING),
                            }
                        )
                    ),
                    'invalid_roll_numbers': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'file_name': openapi.Schema(type=openapi.TYPE_STRING),
                                'roll_number': openapi.Schema(type=openapi.TYPE_STRING),
                                'error': openapi.Schema(type=openapi.TYPE_STRING),
                            }
                        )
                    ),
                    'evaluation_summary': openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'does_not_exist_files': openapi.Schema(
                                type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                            'already_evaluated_files': openapi.Schema(
                                type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                            'evaluated_now_files': openapi.Schema(
                                type=openapi.TYPE_ARRAY,
                                items=openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'file_name': openapi.Schema(type=openapi.TYPE_STRING),
                                        'docx_link': openapi.Schema(type=openapi.TYPE_STRING),
                                        'roll_number': openapi.Schema(type=openapi.TYPE_STRING),
                                    }
                                )
                            ),
                            'failed_evaluations': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT))
                        }
                    )
                }
            )),
            400: openapi.Response("Bad Request", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={'error': openapi.Schema(type=openapi.TYPE_STRING)}
            )),
            500: openapi.Response("Internal Server Error", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={'error': openapi.Schema(type=openapi.TYPE_STRING)}
            )),
        }
    )
    def post(self, request):
        logger.info("AnswerWithQuestionEvaluationView class activated.")

        school_name = request.data.get("school_name")
        academic_year = request.data.get("academic_year")
        selected_class = request.data.get("class")
        selected_exam = request.data.get("exam_type")
        selected_subject = request.data.get("subject")
        teacher_roll_number = request.data.get("teacher_roll_number")

        logger.info(f'Received parameters: school_name={school_name}, academic_year={academic_year}, '
                             f'selected_class={selected_class}, selected_exam={selected_exam}, '
                             f'selected_subject={selected_subject}, teacher_roll_number={teacher_roll_number}')

        if not all([school_name, academic_year, selected_class, selected_exam, selected_subject, teacher_roll_number]):
            logger.warning("Missing required parameters for evaluation.")
            return Response(
                {"error": "All required parameters (school_name, academic year, class, examination type, subject, teacher_roll_number) are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        question_file_uploaded = request.FILES.get("question_file")
        question_paper_link = request.data.get("question_paper_link")
        logger.debug(f"question_file_uploaded: {question_file_uploaded}")
        logger.debug(f"question_paper_link: {question_paper_link}")

        if not question_file_uploaded and not question_paper_link:
            logger.warning("Neither 'question_file' nor 'question_paper_link' was provided.")
            return Response(
                {"error": "Either 'question_file' (uploaded file) or 'question_paper_link' (path to existing file) must be provided."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if question_file_uploaded and question_paper_link:
            logger.warning("Both 'question_file' and 'question_paper_link' were provided. Cannot proceed.")
            return Response(
                {"error": "Cannot provide both 'question_file' and 'question_paper_link'. Please choose only one."},
                status=status.HTTP_400_BAD_REQUEST
            )

        uploaded_files = request.FILES.getlist("files")
        if not uploaded_files:
            logger.warning("No answer sheet files ('files') were provided.")
            return Response(
                {"error": "At least one answer sheet file ('files') is required."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        valid_extensions = (".jpg", ".jpeg", ".png", ".pdf", ".docx")

        temp_question_path = None
        question_file_extension = None
        
        if question_file_uploaded:
            if not question_file_uploaded.name.lower().endswith(valid_extensions):
                logger.error(f"Unsupported file type for uploaded question paper: .{question_file_uploaded.name.split('.')[-1]}")
                return Response(
                    {"error": f"Unsupported file type for uploaded question paper: .{question_file_uploaded.name.split('.')[-1]}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            question_file_extension = question_file_uploaded.name.lower().split('.')[-1]
        elif question_paper_link:
            parsed_url = requests.utils.urlparse(question_paper_link)
            path_in_url = parsed_url.path
            
            if settings.MEDIA_URL and path_in_url.startswith(settings.MEDIA_URL):
                relative_path_from_media = path_in_url[len(settings.MEDIA_URL):]
                temp_question_path = os.path.join(settings.MEDIA_ROOT, relative_path_from_media)
                logger.debug(f"Constructed local question path from link: {temp_question_path}")
            else:
                logger.warning(f"Question paper link '{question_paper_link}' does not start with MEDIA_URL '{settings.MEDIA_URL}'. Attempting to use as relative to MEDIA_ROOT.")
                temp_question_path = os.path.join(settings.MEDIA_ROOT, path_in_url.lstrip('/'))
                logger.debug(f"Attempting local path: {temp_question_path}")

            if not os.path.exists(temp_question_path):
                logger.error(f"Question paper file not found on server at the provided link/path: {question_paper_link}")
                return Response(
                    {"error": f"Question paper file not found on server at the provided link/path: {question_paper_link}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            question_file_extension = temp_question_path.lower().split('.')[-1]
            if not question_file_extension in [ext.lstrip('.') for ext in valid_extensions]:
                logger.error(f"Unsupported file type for linked question paper: .{question_file_extension}")
                return Response(
                    {"error": f"Unsupported file type for linked question paper: .{question_file_extension}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

        for ans_file in uploaded_files:
            if not ans_file.name.lower().endswith(valid_extensions):
                logger.error(f"Unsupported file type for answer sheet {ans_file.name}: .{ans_file.name.split('.')[-1]}")
                return Response(
                    {"error": f"Unsupported file type for answer sheet {ans_file.name}: .{ans_file.name.split('.')[-1]}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

        successful_evaluations = []
        failed_evaluations = []
        invalid_roll_numbers = [] # This list will be for truly unparsable filenames or other generic data issues.
        
        does_not_exist_files = [] # For students not found in DB
        already_evaluated_files = []
        evaluated_now_files = []

        try:
            base_path = os.path.join(settings.MEDIA_ROOT, "temp")
            os.makedirs(base_path, exist_ok=True)
            logger.info(f"Temporary directory created at: {base_path}")
            
            if question_file_uploaded:
                temp_question_path = os.path.join(base_path, question_file_uploaded.name)
                with open(temp_question_path, "wb") as f1:
                    for chunk in question_file_uploaded.chunks():
                        f1.write(chunk)
                logger.info(f"Temporary uploaded question file saved at: {temp_question_path}")
            
            current_question_source_path = temp_question_path
            
            question_ai_input_data = {'image_buffers': [], 'text_content': ''}
            report_question_content = {'type': '', 'data': None}

            if question_file_extension in ["jpg", "jpeg", "png"]:
                with open(current_question_source_path, "rb") as f:
                    question_ai_input_data['image_buffers'].append(BytesIO(f.read()))
                report_question_content['type'] = 'image'
                report_question_content['data'] = [current_question_source_path]
                logger.info(f"Question file identified as image: {current_question_source_path}")
            elif question_file_extension == "pdf":
                logger.info("Processing question PDF...")
                if fitz:
                    q_img_buffers, q_text = self._process_pdf_to_images_and_text(current_question_source_path)
                    question_ai_input_data['image_buffers'] = q_img_buffers
                    question_ai_input_data['text_content'] = q_text
                    report_question_content['type'] = 'pdf'
                    report_question_content['data'] = q_img_buffers
                    logger.info("Question PDF processed successfully.")
                else:
                    logger.error("PyMuPDF (fitz) is required for PDF processing but not installed.")
                    raise ImportError("PyMuPDF (fitz) is required for PDF processing but not installed.")
            elif question_file_extension == "docx":
                logger.info("Processing question DOCX...")
                if docxDocument: # Using docxDocument as provided in imports
                    q_text = self._process_docx_to_text(current_question_source_path)
                    question_ai_input_data['text_content'] = q_text
                    report_question_content['type'] = 'text_with_latex'
                    report_question_content['data'] = q_text
                    logger.info("Question DOCX processed successfully.")
                else:
                    logger.error("python-docx is required for DOCX processing but not installed.")
                    raise ImportError("python-docx is required for DOCX processing but not installed.")

            if not (question_ai_input_data['image_buffers'] or question_ai_input_data['text_content']):
                logger.error("Failed to process question file for AI analysis. Ensure file is valid and contains content.")
                raise ValueError("Failed to process question file for AI analysis. Ensure file is valid and contains content.")

            ai_helper = OpenAIHelper() # Assuming OpenAIHelper is correctly imported and available
            SC_DB_URL = config('SC_DB_URL') # Assuming decouple.config is available
            if not SC_DB_URL:
                logger.critical("SC_DB_URL environment variable is not configured.")
                return Response(
                    {"error": "Server configuration error: Database URL is not set."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

            for uploaded_file in uploaded_files:
                temp_answer_path = None
                roll_number = None
                student_section = None
                
                try: # Outer try-block for individual answer sheet processing
                    temp_answer_path = os.path.join(base_path, uploaded_file.name)
                    with open(temp_answer_path, "wb") as f2:
                        for chunk in uploaded_file.chunks():
                            f2.write(chunk)
                    logger.info(f"Temporary answer file saved at: {temp_answer_path}")

                    file_name_without_extension = os.path.splitext(uploaded_file.name)[0]
                    file_name_without_extension_cleaned = file_name_without_extension.strip()
                    roll_number_match = re.search(r'([a-zA-Z0-9]+)$', file_name_without_extension_cleaned)
                    if roll_number_match:
                        roll_number = roll_number_match.group(1)
                        logger.debug(f"Extracted roll number: {roll_number} from {uploaded_file.name}")
                    else:
                        logger.warning(f"Could not extract roll number from filename: {uploaded_file.name}")
                        # This is a ValueError scenario, add to invalid_roll_numbers
                        invalid_roll_numbers.append({
                            "file_name": uploaded_file.name,
                            "roll_number": "N/A",
                            "error": f"Could not extract roll number from filename: {uploaded_file.name}. Please ensure filename contains roll number (e.g., 'Sheet_S123.pdf')."
                        })
                        # Skip to next file, but ensure it's not counted as a general processing failure
                        continue
                    
                    get_section_url = urljoin(SC_DB_URL, "api/get-section-of-roll-number/")
                    section_payload = {
                        "target_school_db_name": "School_" + school_name.replace(" ", "_"),
                        "roll_number": roll_number,
                        "class": selected_class,
                    }
                    logger.info(f"Fetching section for roll number {roll_number} from {get_section_url} with payload {section_payload}")
                    
                    try: # Innermost try-block for DB call specific HTTP errors
                        section_response = requests.post(get_section_url, json=section_payload, timeout=10)
                        section_response.raise_for_status() # Raises HTTPError for 4xx/5xx responses
                        section_data = section_response.json()
                        student_section = section_data.get('section')
                        if not student_section:
                            logger.warning(f"Section not found for roll number {roll_number} in the database (API response missing section).")
                            # Explicitly handle this as a "does_not_exist"
                            does_not_exist_files.append(uploaded_file.name)
                            invalid_roll_numbers.append({
                                "file_name": uploaded_file.name,
                                "roll_number": roll_number,
                                "error": "Student section could not be determined from the database response."
                            })
                            continue # Skip to next file
                        logger.info(f"Retrieved section for {roll_number}: {student_section}")

                    except requests.exceptions.HTTPError as http_err:
                        if http_err.response.status_code == 404:
                            logger.warning(f"Student roll number {roll_number} does not exist in the database for the given class/section (404 Not Found).")
                            does_not_exist_files.append(uploaded_file.name)
                            invalid_roll_numbers.append({
                                "file_name": uploaded_file.name,
                                "roll_number": roll_number,
                                "error": "Student roll number not found in the database for the given class/section."
                            })
                            continue # Skip to next file
                        else:
                            # Re-raise other HTTP errors to be caught by outer RequestException
                            raise # This re-raises to the `except requests.exceptions.RequestException as e:` block below
                    except requests.exceptions.RequestException as db_req_err:
                        logger.warning(f"Failed to retrieve section for {roll_number} from DB (network/timeout error). Using default section 'A'. Error: {db_req_err}")
                        selected_section = "A"  # Use default section 'A' on connection error
                        logger.info(f"Using default section '{selected_section}' for roll number {roll_number}")
                        
                        # Remove this roll number from does_not_exist_files if it was added earlier
                        does_not_exist_files = [f for f in does_not_exist_files if f != uploaded_file.name]
                        continue # Skip to next file


                    # --- Continue with existing logic for evaluation if student_section is valid ---
                    # ... (rest of the file processing logic for a single uploaded_file) ...

                    answer_file_extension = uploaded_file.name.lower().split('.')[-1]
                    answer_ai_input_data = {'image_buffers': [], 'text_content': ''}
                    report_answer_content = {'type': '', 'data': None}

                    if answer_file_extension in ["jpg", "jpeg", "png"]:
                        with open(temp_answer_path, "rb") as f:
                            answer_ai_input_data['image_buffers'].append(BytesIO(f.read()))
                        report_answer_content['type'] = 'image'
                        report_answer_content['data'] = [temp_answer_path]
                        logger.info(f"Answer file identified as image: {temp_answer_path}")
                    elif answer_file_extension == "pdf":
                        logger.info("Processing answer PDF...")
                        if fitz:
                            a_img_buffers, a_text = self._process_pdf_to_images_and_text(temp_answer_path)
                            answer_ai_input_data['image_buffers'] = a_img_buffers
                            answer_ai_input_data['text_content'] = a_text
                            report_answer_content['type'] = 'pdf'
                            report_answer_content['data'] = a_img_buffers
                            logger.info("Answer PDF processed successfully.")
                        else:
                            logger.error("PyMuPDF (fitz) is required for PDF processing but not installed.")
                            failed_evaluations.append({
                                "roll_number": roll_number,
                                "error": "Server configuration error: PyMuPDF (PDF library) not installed."
                            })
                            continue
                    elif answer_file_extension == "docx":
                        logger.info("Processing answer DOCX...")
                        if docxDocument:
                            a_text = self._process_docx_to_text(temp_answer_path)
                            answer_ai_input_data['text_content'] = a_text
                            report_answer_content['type'] = 'text_with_latex'
                            report_answer_content['data'] = a_text
                            logger.info("Answer DOCX processed successfully.")
                        else:
                            logger.error("python-docx is required for DOCX processing but not installed.")
                            failed_evaluations.append({
                                "roll_number": roll_number,
                                "error": "Server configuration error: python-docx (DOCX library) not installed."
                            })
                            continue

                    if not (answer_ai_input_data['image_buffers'] or answer_ai_input_data['text_content']):
                        logger.error("Failed to process answer file for AI analysis. Ensure file is valid and contains content.")
                        failed_evaluations.append({
                            "roll_number": roll_number,
                            "error": "Failed to extract content for AI analysis. Ensure file is valid and contains content."
                        })
                        continue

                    target_school_db_name = "School_" + school_name.replace(" ", "_")
                    test_name = selected_exam.lower()

                    evaluation_check_endpoint = urljoin(SC_DB_URL, "api/student-evaluation/")
                    evaluation_check_payload = {
                        "target_school_db_name": target_school_db_name,
                        "test_name": test_name,
                        "roll_number": roll_number,
                        "subject": selected_subject,
                        "class" : selected_class,
                        "section" : student_section
                    }
                    logger.info(f"Checking evaluation status for {roll_number} from {evaluation_check_endpoint} with payload {evaluation_check_payload}")

                    response = requests.post(evaluation_check_endpoint, json=evaluation_check_payload, timeout=10)
                    response.raise_for_status()
                    api_response_json = response.json()
                    logger.info(f"Evaluation API call successful: {api_response_json}")

                    api_status = api_response_json.get('status')
                    student_info = api_response_json.get('student_info')
                    api_status_name = student_info.get('name') if student_info else None
                    
                    if api_status == "evaluated":
                        logger.info(f"Student {roll_number} is already evaluated. Skipping re-evaluation.")
                        successful_evaluations.append({
                            "roll_number": roll_number,
                            "message": "The evaluation is already done. Please check the report section."
                        })
                        already_evaluated_files.append(uploaded_file.name)
                        continue
                    elif api_status == "does_not_exist":
                        logger.warning(f"Student roll number {roll_number} does not exist in the database for the given class/section (from student-evaluation API).")
                        does_not_exist_files.append(uploaded_file.name)
                        invalid_roll_numbers.append({
                            "file_name": uploaded_file.name,
                            "roll_number": roll_number,
                            "error": "Student roll number not found in the database for the given class/section."
                        })
                        continue
                    elif api_status == "needs_evaluation":
                        logger.info(f"Status for {roll_number} is 'needs_evaluation', proceeding with evaluation.")
                        
                        analysis_result = ai_helper.analyze_question_answer_pair_ai(
                            question_path=question_ai_input_data,
                            answer_path=answer_ai_input_data
                        )
                        logger.info(f"AI analysis completed for {roll_number}.")

                        student_total_marks_from_ai = 0.0
                        overall_total_marks_from_ai = 0.0
                        student_marks_match = re.search(r"Student Total Marks:\s*([0-9.]+)\s*/\s*([0-9.]+)", analysis_result)
                        if student_marks_match:
                            try:
                                student_total_marks_from_ai = float(student_marks_match.group(1).strip())
                                overall_total_marks_from_ai = float(student_marks_match.group(2).strip())
                                logger.debug(f"Extracted Student Total Marks: {student_total_marks_from_ai}, Overall Total Marks: {overall_total_marks_from_ai}")
                            except ValueError:
                                logger.warning("Could not parse student or overall total marks from AI. Defaulting to 0.")
                        elif re.search(r"Total Marks:\s*([0-9.]+)", analysis_result):
                            try:
                                overall_total_marks_from_ai = float(re.search(r"Total Marks:\s*([0-9.]+)", analysis_result).group(1).strip())
                                logger.debug(f"Extracted Overall Total Marks (fallback): {overall_total_marks_from_ai}")
                            except ValueError:
                                logger.warning("Could not parse Total Marks from AI output. Defaulting to 0.")
                                
                        teacher_focused_topics = ""
                        teacher_focused_topics_match = re.search(r"TeacherFocusedTopics:\s*(.*?)(?:\n|$)", analysis_result)
                        if teacher_focused_topics_match:
                            teacher_focused_topics = teacher_focused_topics_match.group(1).strip()
                            logger.debug(f"Extracted TeacherFocusedTopics: {teacher_focused_topics}")


                        docx_filename, student_total_marks_for_report, overall_areas_of_improvement, overall_achievements, parsed_questions_with_marks = self._save_evaluation_report(
                            analysis_result, report_question_content, report_answer_content,
                            academic_year, selected_class, student_section, selected_exam, selected_subject
                        )
                        logger.info(f"Evaluation report generated for {roll_number} at {docx_filename}")

                        media_root = os.path.abspath(settings.MEDIA_ROOT)
                        docx_relative_path = os.path.relpath(docx_filename, media_root).replace("\\", "/")
                        media_base_url = f"http://{request.get_host().split(':')[0]}:8080{settings.MEDIA_URL}"
                        docx_url = urljoin(media_base_url, docx_relative_path)
                        logger.debug(f"Generated DOCX URL: {docx_url}")
                        
                        formatted_school_db_name_updated = 'School_' + school_name.replace(" ", "_")
                        snake_case_exam_name = selected_exam.lower()

                        create_table_payload = {
                            "target_school_db_name": formatted_school_db_name_updated,
                            "test_name": snake_case_exam_name,
                            "subject": selected_subject
                        }
                        create_table_url = urljoin(SC_DB_URL, "api/student-table-creation/")
                        logger.info(f"Calling create_table_url: {create_table_url} with payload: {create_table_payload}")
                        try:
                            create_table_response = requests.post(create_table_url, json=create_table_payload, timeout=10)
                            create_table_response.raise_for_status()
                            logger.info(f"Table creation successful: {create_table_response.json()}")
                        except requests.exceptions.Timeout:
                            logger.error("Error: student-table-creation/ request timed out.")
                        except requests.exceptions.RequestException as req_err:
                            logger.error(f"Error calling student-table-creation/: {req_err}")
                        except Exception as e:
                            logger.exception(f"Unexpected error during table creation: {e}")

                        insert_data_payload = {
                            "db_name": formatted_school_db_name_updated,
                            "test_name": snake_case_exam_name,
                            "name": api_status_name,
                            "roll_number": roll_number,
                            "class": selected_class,
                            "section": student_section,
                            "subject": selected_subject,
                            "academic_year":academic_year,
                            "total_marks": overall_total_marks_from_ai,
                            "student_marks": student_total_marks_from_ai,
                            "evaluation_report_link": docx_url,
                            "improvements":overall_areas_of_improvement,
                            "achievements":overall_achievements
                        }
                        
                        insert_data_url = urljoin(SC_DB_URL, "api/insert-test-data/")
                        logger.info(f"Calling insert_data_url: {insert_data_url} with payload: {insert_data_payload}")

                        inserted_test_unique_id = None
                        questions_inserted_successfully = False

                        try:
                            logger.debug("Attempting to insert test data.")
                            insert_data_response = requests.post(insert_data_url, json=insert_data_payload, timeout=10)
                            insert_data_response.raise_for_status()
                            insert_response_json = insert_data_response.json()
                            logger.info(f"Insert test data successful: {insert_response_json}")
                            inserted_test_unique_id = insert_response_json.get('unique_id')

                            if inserted_test_unique_id and parsed_questions_with_marks:
                                logger.info("In test paper question entry section.")
                                insert_questions_url = urljoin(SC_DB_URL, "api/insert-test-questions/")
                                insert_questions_payload = {
                                    "test_unique_id": inserted_test_unique_id,
                                    "expected_total_marks": sum(q['marks'] for q in parsed_questions_with_marks),
                                    "questions_data": parsed_questions_with_marks
                                }
                                logger.debug(f'insert_questions_payload: {insert_questions_payload}')
                                logger.info(f"Calling insert_questions_url: {insert_questions_url} with payload (excluding full questions_data for brevity): {{'test_unique_id': '{inserted_test_unique_id}', 'expected_total_marks': {insert_questions_payload['expected_total_marks']}, 'num_questions': {len(parsed_questions_with_marks)}}}")
                                
                                questions_response = requests.post(insert_questions_url, json=insert_questions_payload, timeout=20)
                                questions_response.raise_for_status()
                                logger.info(f"Questions insertion successful: {questions_response.json()}")
                                questions_inserted_successfully = True
                            elif not parsed_questions_with_marks:
                                logger.warning(f"No questions parsed from AI output for {roll_number}, skipping questions insertion.")
                                questions_inserted_successfully = False
                            else:
                                logger.warning(f"No unique_id obtained for {roll_number}, skipping questions insertion.")
                                questions_inserted_successfully = False

                        except requests.exceptions.Timeout:
                            logger.error("Error: api/insert-test-data/ or api/insert-test-questions/ request timed out.")
                            failed_evaluations.append({
                                "roll_number": roll_number,
                                "error": "Database insert (main or questions) timed out. Data might be incomplete."
                            })
                            continue
                        except requests.exceptions.RequestException as req_err:
                            error_details = req_err.response.text if req_err.response else str(req_err)
                            logger.error(f"Error calling database insert/questions API: {error_details}")
                            failed_evaluations.append({
                                "roll_number": roll_number,
                                "error": f"Failed to insert test data or questions into DB: {error_details}"
                            })
                            continue
                        except Exception as e:
                            logger.exception(f"Unexpected error during data insertion: {e}")
                            failed_evaluations.append({
                                "roll_number": roll_number,
                                "error": f"Unexpected error during database operations: {str(e)}"
                            })
                            continue
                        
                        if teacher_focused_topics:
                            teacher_topic_focus_url = urljoin(SC_DB_URL, "api/teacher-topic-focus-data/")
                            teacher_topic_payload = {
                                "school_name": school_name,
                                "subject": selected_subject,
                                "target_exam_date": datetime.now().strftime("%Y-%m-%d"),
                                "academic_year": academic_year,
                                "class": selected_class,
                                "exam_type": selected_exam,
                                "teacher_roll_number": teacher_roll_number,
                                "topics_to_be_focused": teacher_focused_topics
                            }
                            logger.info(f"Calling teacher_topic_focus_url: {teacher_topic_focus_url} with payload: {teacher_topic_payload}")
                            try:
                                topic_focus_response = requests.post(teacher_topic_focus_url, json=teacher_topic_payload, timeout=10) # Fixed to use json=payload
                                topic_focus_response.raise_for_status()
                                logger.info(f"Teacher topic focus data insertion successful: {topic_focus_response.json()}")
                            except requests.exceptions.Timeout:
                                logger.error("Error: teacher-topic-focus-data/ request timed out.")
                            except requests.exceptions.RequestException as req_err:
                                logger.error(f"Error calling teacher-topic-focus-data/: {req_err}")
                            except Exception as e:
                                logger.exception(f"Unexpected error during teacher topic focus data insertion: {e}")


                        successful_evaluations.append({
                            "roll_number": roll_number,
                            "analysis_result": analysis_result,
                            "docx_file": docx_url,
                            "test_unique_id": inserted_test_unique_id,
                            "questions_inserted": questions_inserted_successfully,
                        })
                        evaluated_now_files.append({
                            'file_name': uploaded_file.name,
                            'docx_link': docx_url,
                            'roll_number': roll_number,
                        })

                    else: # Catch-all for unexpected api_status from student-evaluation
                        logger.error(f"Unexpected status '{api_status}' from student-evaluation API for {roll_number}: {api_response_json}")
                        failed_evaluations.append({
                            "roll_number": roll_number,
                            "error": f"Unexpected status from student-evaluation API: {api_status}",
                            "details": api_response_json
                        })
                        continue

                except requests.exceptions.RequestException as e: # Catch network/API errors (excluding specifically handled 404s for student-section)
                    logger.error(f"Error communicating with external API for {uploaded_file.name}: {e}", exc_info=True)
                    failed_evaluations.append({
                        "roll_number": roll_number if roll_number else uploaded_file.name,
                        "error": f"Error communicating with external API for {uploaded_file.name}: {str(e)}"
                    })
                except ValueError as e: # Catch general ValueError (e.g., from initial roll number extraction if not handled above)
                    logger.warning(f"File name or data parsing error for {uploaded_file.name}: {e}", exc_info=True)
                    invalid_roll_numbers.append({
                        "file_name": uploaded_file.name,
                        "roll_number": roll_number if roll_number else "N/A",
                        "error": f"File name or data parsing error for {uploaded_file.name}: {str(e)}"
                    })
                except ImportError as e: # Catch missing library errors
                    logger.error(f"Required library for file processing is missing for {uploaded_file.name}: {e}", exc_info=True)
                    failed_evaluations.append({
                        "roll_number": roll_number if roll_number else uploaded_file.name,
                        "error": f"Required library for file processing is missing for {uploaded_file.name}: {str(e)}"
                    })
                except Exception as e: # General catch-all for any other unexpected errors during single file processing
                    logger.exception(f"An internal server error occurred during processing {uploaded_file.name}: {e}")
                    failed_evaluations.append({
                        "roll_number": roll_number if roll_number else uploaded_file.name,
                        "error": f"An internal server error occurred during processing {uploaded_file.name}: {str(e)}"
                    })
                finally:
                    if temp_answer_path and os.path.exists(temp_answer_path):
                        os.remove(temp_answer_path)
                        logger.debug(f"Cleaned up temporary answer file: {temp_answer_path}")

        except Exception as e: # Outer-most catch for critical errors in batch setup/question file processing
            logger.critical(f"An unexpected error occurred during initial file processing or batch setup: {e}", exc_info=True)
            return Response(
                {"error": f"An unexpected error occurred during initial file processing or batch setup: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        finally:
            if question_file_uploaded and temp_question_path and os.path.exists(temp_question_path):
                os.remove(temp_question_path)
                logger.debug(f"Cleaned up temporary uploaded question file: {temp_question_path}")
            elif not question_file_uploaded and temp_question_path:
                logger.debug(f"Question file was from a link, not deleting original source: {temp_question_path}")

        logger.info("Batch evaluation process completed for all files.")
        
        # Return DOCX file instead of JSON
        if successful_evaluations and successful_evaluations[0].get('docx_file'):
            docx_path = successful_evaluations[0]['docx_file']
            if os.path.exists(docx_path):
                with open(docx_path, 'rb') as f:
                    response = Response(f.read(), content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
                    response['Content-Disposition'] = f'attachment; filename="{os.path.basename(docx_path)}"'
                    return response
            else:
                return Response(
                    {"error": "DOCX file not found after generation"}, 
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

        # Fallback to JSON if no DOCX generated
        return Response({
            "error": "No DOCX file generated",
            "successful_evaluations": successful_evaluations,
            "failed_evaluations": failed_evaluations,
            "invalid_roll_numbers": invalid_roll_numbers,
            "evaluation_summary": {
                "does_not_exist_files": does_not_exist_files,
                "already_evaluated_files": already_evaluated_files,
                "evaluated_now_files": evaluated_now_files,
                "failed_evaluations": failed_evaluations
            },
        }, status=status.HTTP_400_BAD_REQUEST)

    def _process_pdf_to_images_and_text(self, pdf_path):
        logger.debug(f"Attempting to process PDF: {pdf_path}")
        # Requires 'fitz' (PyMuPDF)
        image_buffers = []
        extracted_text = ""
        try:
            doc = fitz.open(pdf_path)
            for page_num in range(doc.page_count):
                page = doc.load_page(page_num)
                pix = page.get_pixmap()
                img_data = pix.pil_tobytes(format="png")
                img_buffer = BytesIO(img_data)
                img_buffer.seek(0)
                image_buffers.append(img_buffer)
                extracted_text += page.get_text() + "\n"
            doc.close()
            logger.debug(f"Successfully processed PDF: {pdf_path}, extracted {len(image_buffers)} pages and text.")
        except Exception as e:
            logger.exception(f"Error processing PDF: {pdf_path}. Error: {e}")
            raise
        return image_buffers, extracted_text

    def _process_docx_to_text(self, docx_path):
        logger.debug(f"Attempting to process DOCX: {docx_path}")
        # Requires 'docxDocument' (python-docx)
        full_text = []
        try:
            doc = docxDocument(docx_path)
            for para in doc.paragraphs:
                full_text.append(para.text)
            logger.debug(f"Successfully processed DOCX: {docx_path}, extracted text content.")
        except Exception as e:
            logger.exception(f"Error processing DOCX: {docx_path}. Error: {e}")
            raise
        return "\n".join(full_text)

    def _save_evaluation_report(self, text, question_content_representation, original_answer_content_representation, academic_year, selected_class, selected_section, selected_exam, selected_subject):
        logger.info("Saving evaluation report with DOCX support.")
        
        # Create necessary directories
        base_path = os.path.join(settings.MEDIA_ROOT, "evaluation_reports/")
        os.makedirs(base_path, exist_ok=True)
        logger.debug(f"Report directory ensured at: {base_path}")

        # Generate a timestamp for the filename
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        docx_filename = f"{timestamp}_{selected_subject}_evaluation_report.docx"
        docx_filepath = os.path.join(base_path, docx_filename)

        try:
            # Generate the DOCX report using our new method
            docx_buffer = self._generate_docx_evaluation_report(
                text=text,
                original_question_file_info=question_content_representation,
                original_answer_file_info=original_answer_content_representation,
                academic_year=academic_year,
                selected_class=selected_class,
                selected_section=selected_section,
                selected_exam=selected_exam,
                selected_subject=selected_subject
            )
            
            # Save the DOCX to a file
            with open(docx_filepath, 'wb') as f:
                f.write(docx_buffer.getbuffer())
            
            logger.info(f"Successfully saved evaluation report to: {docx_filepath}")
            return docx_filepath
            
        except Exception as e:
            logger.exception(f"Error generating or saving DOCX report: {e}")
            # Fall back to the original LaTeX method if DOCX generation fails
            logger.warning("Falling back to LaTeX report generation")
            return self._generate_evaluation_report_content(
                text=text,
                original_question_file_info=question_content_representation,
                original_answer_file_info=original_answer_content_representation,
                academic_year=academic_year,
                selected_class=selected_class,
                selected_section=selected_section,
                selected_exam=selected_exam,
                selected_subject=selected_subject
            )


            parsed_question_blocks = []
            # Updated regex to match "Question N:" or "Question N[a-zA-Z]:"
            first_question_match = re.search(r"Question\s+\d+[a-zA-Z]*:", cleaned_text_for_questions)
            
            if first_question_match:
                content_after_preamble = cleaned_text_for_questions[first_question_match.start():]
                
                # Split by 'Question N:' or 'Question N[a-zA-Z]:' to get individual question blocks
                matches = list(re.finditer(r"(Question\s+\d+[a-zA-Z]*:)", content_after_preamble))
                
                for i, match in enumerate(matches):
                    question_header = match.group(0)
                    start_index = match.end()
                    
                    if i + 1 < len(matches):
                        end_index = matches[i+1].start()
                    else:
                        end_index = len(content_after_preamble)
                    
                    question_body = content_after_preamble[start_index:end_index].strip()
                    parsed_question_blocks.append(question_header + "\n" + question_body)
            else:
                logger.warning("No question blocks found in the text after cleaning.")

            logger.debug(f"Parsed question content blocks count: {len(parsed_question_blocks)}")

        except Exception as e:
            logger.exception(f"Error splitting GPT response or extracting overall summary/total marks: {e}")
            raise

        for idx, q_block in enumerate(parsed_question_blocks, 1):
            try:
                logger.info(f"Processing Question {idx}")
                doc.add_page_break()
                doc.add_heading(f"Question {idx}", level=2)

                # Call parse_gpt_output_per_question to get all details, including question_total_marks
                steps, feedback, score_str, score_explanation, original_question_content, student_answer_text, ai_answer_text, question_total_marks_for_db = self.parse_gpt_output_per_question(q_block)

                student_obtained_marks_for_question = 0.0

                if score_str:
                    try:
                        score_parts = score_str.split('/')
                        if len(score_parts) == 2:
                            student_obtained_marks_for_question = float(score_parts[0].strip())
                        elif len(score_parts) == 1:
                            student_obtained_marks_for_question = float(score_parts[0].strip())
                    except ValueError:
                        logger.warning(f"Could not parse student obtained score '{score_str}' for question {idx}. Setting student obtained marks to 0.")
                        student_obtained_marks_for_question = 0.0


                if original_question_content and question_total_marks_for_db is not None and student_answer_text is not None and ai_answer_text is not None:
                    parsed_questions_with_marks.append({
                        "question_text": original_question_content, # Clean question content without [X Marks]
                        "marks": question_total_marks_for_db, # Total marks for this question (from each_question_marks)
                        "teachers_marks": student_obtained_marks_for_question, # Student's score
                        "student_answer": student_answer_text,
                        "ai_answer": ai_answer_text,
                        "question_marks": student_obtained_marks_for_question # Redundant with teachers_marks, confirm desired usage
                    })
                    logger.debug(f"Question {idx} data prepared for DB insertion.")
                else:
                    logger.warning(f"Skipping question {idx} for DB insertion due to missing required data: "
                                         f"question_text={bool(original_question_content)}, marks={bool(question_total_marks_for_db is not None)}, "
                                         f"student_answer={bool(student_answer_text)}, ai_answer={bool(ai_answer_text)}")


                # --- Generate separate images for Original Question, Student Answer, and Correct Answer/Solution ---
                # Requires 'Inches' from docx.shared
                # Requires 'matplotlib.pyplot as plt'
                # Requires 'textwrap'

                # 1. Original Question Section
                if original_question_content:
                    doc.add_heading("Original Question:", level=3)
                    # Check for diagram placeholders in the question
                    question_segments = re.split(r'(\[DIAGRAM:.*?\])', original_question_content, flags=re.IGNORECASE | re.DOTALL)
                    
                    for segment in question_segments:
                        if not segment.strip():
                            continue
                            
                        # Handle diagram placeholders
                        diagram_match = re.match(r'\[DIAGRAM:(.*?)\]', segment, re.IGNORECASE)
                        if diagram_match:
                            diagram_filename = diagram_match.group(1).strip()
                            diagram_path = os.path.join(diagrams_dir, diagram_filename)
                            if os.path.exists(diagram_path):
                                try:
                                    doc.add_picture(diagram_path, width=Inches(4.5))
                                    doc.add_paragraph("")  # Add space after image
                                    logger.debug(f"Diagram '{diagram_filename}' added to question {idx}")
                                except Exception as e:
                                    logger.error(f"Error adding diagram '{diagram_path}' to question: {e}")
                            else:
                                logger.warning(f"Diagram file not found: {diagram_path}")
                        else:
                            # Handle regular text and math content
                            question_buffer = self.render_math_content([("", segment)], title="Question Content")
                            if question_buffer:
                                doc.add_picture(question_buffer, width=Inches(5.5))
                                doc.add_paragraph("")  # Add space after content
                
                # 2. Student's Answer Section
                if student_answer_text:
                    doc.add_heading("Student's Answer:", level=3)
                    # Check for diagram placeholders in the student's answer
                    answer_segments = re.split(r'(\[DIAGRAM:.*?\])', student_answer_text, flags=re.IGNORECASE | re.DOTALL)
                    
                    for segment in answer_segments:
                        if not segment.strip():
                            continue
                            
                        # Handle diagram placeholders
                        diagram_match = re.match(r'\[DIAGRAM:(.*?)\]', segment, re.IGNORECASE)
                        if diagram_match:
                            diagram_filename = diagram_match.group(1).strip()
                            diagram_path = os.path.join(diagrams_dir, diagram_filename)
                            if os.path.exists(diagram_path):
                                try:
                                    doc.add_picture(diagram_path, width=Inches(4.5))
                                    doc.add_paragraph("")  # Add space after image
                                    logger.debug(f"Student's diagram '{diagram_filename}' added to question {idx}")
                                except Exception as e:
                                    logger.error(f"Error adding student's diagram '{diagram_path}': {e}")
                            else:
                                logger.warning(f"Student's diagram file not found: {diagram_path}")
                        else:
                            # Handle regular text and math content
                            answer_buffer = self.render_math_content([("", segment)], title="Student's Answer")
                            if answer_buffer:
                                doc.add_picture(answer_buffer, width=Inches(5.5))
                                doc.add_paragraph("")  # Add space after content
                
                # 3. Correct Answer/Solution Section
                if ai_answer_text:
                    doc.add_heading("Correct Answer/Solution:", level=3)
                    # Check for diagram placeholders in the correct answer
                    solution_segments = re.split(r'(\[DIAGRAM:.*?\])', ai_answer_text, flags=re.IGNORECASE | re.DOTALL)
                    
                    for segment in solution_segments:
                        if not segment.strip():
                            continue
                            
                        # Handle diagram placeholders
                        diagram_match = re.match(r'\[DIAGRAM:(.*?)\]', segment, re.IGNORECASE)
                        if diagram_match:
                            diagram_filename = diagram_match.group(1).strip()
                            diagram_path = os.path.join(diagrams_dir, diagram_filename)
                            if os.path.exists(diagram_path):
                                try:
                                    doc.add_picture(diagram_path, width=Inches(4.5))
                                    doc.add_paragraph("")  # Add space after image
                                    logger.debug(f"Solution diagram '{diagram_filename}' added to question {idx}")
                                except Exception as e:
                                    logger.error(f"Error adding solution diagram '{diagram_path}': {e}")
                            else:
                                logger.warning(f"Solution diagram file not found: {diagram_path}")
                        else:
                            # Handle regular text and math content
                            solution_buffer = self.render_math_content([("", segment)], title="Correct Solution")
                            if solution_buffer:
                                doc.add_picture(solution_buffer, width=Inches(5.5))
                                doc.add_paragraph("")  # Add space after content

                # Add score, score explanation, and feedback as regular text (they don't contain math, so no image needed)
                if score_str:
                    doc.add_heading("Score:", level=2)
                    doc.add_paragraph(score_str)
                    logger.debug(f"Score added for Question {idx}.")
                if score_explanation:
                    doc.add_heading("Score Explanation:", level=2)
                    doc.add_paragraph(score_explanation)
                    logger.debug(f"Score explanation added for Question {idx}.")
                if feedback:
                    doc.add_heading("Feedback:", level=2)
                    doc.add_paragraph(feedback)
                    logger.debug(f"Feedback added for Question {idx}.")

            except Exception as e:
                logger.exception(f"Error processing Question {idx} for DOCX generation: {e}")
                continue

        # --- Section for Original User Answer Sheet (Scanned/Uploaded) ---
        try:
            doc.add_page_break()
            doc.add_heading("Original User Answer Sheet (Uploaded File)", level=1)
            
            content_type = original_answer_content_representation['type']
            content_data = original_answer_content_representation['data']

            if content_type == "image":
                if content_data and os.path.exists(content_data[0]):
                    doc.add_picture(content_data[0], width=Inches(4.5))
                    logger.debug("Original answer image added to report.")
                else:
                    doc.add_paragraph("Original answer image not found or not provided.")
                    logger.warning("Original answer image not found or not provided.")
            elif content_type == "pdf":
                if content_data:
                    doc.add_paragraph("Original PDF Pages (Answer Sheet):")
                    for i, img_buffer in enumerate(content_data):
                        img_buffer.seek(0)
                        doc.add_picture(img_buffer, width=Inches(4.5))
                        doc.add_paragraph(f"Page {i+1}")
                        doc.add_paragraph("")
                    logger.debug("Original answer PDF pages added to report.")
                else:
                    doc.add_paragraph("Original PDF content (Answer Sheet) could not be displayed.")
                    logger.warning("Original PDF content could not be displayed.")
            elif content_type == "text_with_latex":
                if content_data:
                    doc.add_paragraph("Original DOCX Content (Answer Sheet):")
                    doc.add_paragraph(content_data)
                    logger.debug("Original answer DOCX content added to report.")
                else:
                    doc.add_paragraph("Original DOCX content (Answer Sheet) could not be displayed.")
                    logger.warning("Original DOCX content could not be displayed.")
            doc.add_paragraph("")

        except Exception as e:
            logger.exception(f"Error adding original answer sheet content: {e}")
            doc.add_paragraph(f"Error displaying original answer sheet: {str(e)}")
            
        # --- Section for Original Question Paper (Uploaded/Linked) ---
        if question_content_representation:
            try:
                doc.add_page_break()
                doc.add_heading("Original Question Paper (Uploaded File)", level=1)
                
                content_type = question_content_representation['type']
                content_data = question_content_representation['data']

                if content_type == "image":
                    if content_data and os.path.exists(content_data[0]):
                        doc.add_picture(content_data[0], width=Inches(4.5))
                        logger.debug("Original question image added to report.")
                    else:
                        doc.add_paragraph("Original question image not found or not provided.")
                        logger.warning("Original question image not found or not provided.")
                elif content_type == "pdf":
                    if content_data:
                        doc.add_paragraph("Original PDF Pages (Question Paper):")
                        for i, img_buffer in enumerate(content_data):
                            img_buffer.seek(0)
                            doc.add_picture(img_buffer, width=Inches(4.5))
                            doc.add_paragraph(f"Page {i+1}")
                            doc.add_paragraph("")
                        logger.debug("Original question PDF pages added to report.")
                    else:
                        doc.add_paragraph("Original PDF content (Question Paper) could not be displayed.")
                        logger.warning("Original PDF content could not be displayed.")
                elif content_type == "text_with_latex":
                    if content_data:
                        doc.add_paragraph("Original DOCX Content (Question Paper):")
                        doc.add_paragraph(content_data)
                        logger.debug("Original DOCX content added to report.")
                    else:
                        doc.add_paragraph("Original DOCX content (Question Paper) could not be displayed.")
                        logger.warning("Original DOCX content could not be displayed.")
                doc.add_paragraph("")

            except Exception as e:
                logger.exception(f"Error adding original question paper content: {e}")
                doc.add_paragraph(f"Error displaying original question paper: {str(e)}")


        try:
            doc.add_page_break()
            doc.add_heading("Overall Summary", level=1)

            if overall_areas_of_improvement:
                doc.add_heading("Areas of Improvement:", level=2)
                doc.add_paragraph(overall_areas_of_improvement)
                logger.debug("Overall areas of improvement added to report.")
            else:
                doc.add_paragraph("No specific areas of improvement identified.")
                logger.debug("No specific areas of improvement identified.")

            if overall_achievements:
                doc.add_heading("Achievements:", level=2)
                doc.add_paragraph(overall_achievements)
                logger.debug("Overall achievements added to report.")
            else:
                doc.add_paragraph("No specific achievements noted.")
                logger.debug("No specific achievements noted.")

            doc.save(docx_filename)
            logger.info(f"DOCX file saved to: {docx_filename}")
        except Exception as e:
            logger.exception(f"Error saving DOCX file or adding overall summary/original content: {e}")
            raise

        return docx_filename, student_overall_score_for_report, overall_areas_of_improvement, overall_achievements, parsed_questions_with_marks

    def parse_gpt_output_per_question(self, text):
        logger.debug("Parsing GPT output per question.")
        steps = []
        feedback = ""
        score = ""
        score_explanation = ""
        original_question_content = ""
        student_answer_text = ""
        ai_answer_text = ""
        question_total_marks_from_text = 0

        next_per_question_section_headers_pattern = r"(?:Student's Answer:|Correct answer:|Score:|Score Explanation:|Feedback:|each_question_marks :)"
        global_or_next_question_terminators = r"(?:Question\s+\d+[a-zA-Z]*:|Total Marks:|Student Total Marks:|Overall Achievements:|Overall Areas of Improvement:|$)"
        any_section_terminator_pattern = next_per_question_section_headers_pattern + r"|" + global_or_next_question_terminators

        original_question_match = re.search(r"Original Question:(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if original_question_match:
            original_question_content = original_question_match.group(1).strip()
            logger.debug("Original question content extracted.")
            
        each_question_marks_match = re.search(r"each_question_marks\s*:\s*([0-9.]+)", text)
        if each_question_marks_match:
            try:
                question_total_marks_from_text = float(each_question_marks_match.group(1).strip())
                logger.debug(f"Extracted each_question_marks : {question_total_marks_from_text}")
            except ValueError:
                logger.warning("Could not parse each_question_marks. Defaulting to 0.")
                question_total_marks_from_text = 0

        student_answer_match = re.search(r"Student Answer:\s*(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if student_answer_match:
            student_answer_text = student_answer_match.group(1).strip()
            logger.debug("Student's answer extracted.")
        elif re.search(r"Student's Answer:\s*(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL):
            student_answer_match = re.search(r"Student's Answer:\s*(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
            if student_answer_match:
                student_answer_text = student_answer_match.group(1).strip()
                logger.debug("Student's answer (fallback) extracted.")

        solution_match = re.search(r"Correct answer:(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if solution_match:
            solution_text = solution_match.group(1).strip()
            ai_answer_text = solution_text
            logger.debug("Correct answer extracted.")

            parts = re.split(r"(\$[\s\S]*?\$|\$\$[\s\S]*?\$\$)", solution_text, flags=re.DOTALL)
            i = 0
            while i < len(parts):
                explanation = parts[i].strip()
                equation = parts[i + 1].strip() if i + 1 < len(parts) else ""
                
                if equation.startswith('$$') and equation.endswith('$$'):
                    equation = equation[2:-2].strip()

                if explanation or equation:
                    steps.append((explanation, equation))
                i += 2
            logger.debug(f"Solution steps parsed: {len(steps)} steps.")

        score_match = re.search(r"Score:\s*([0-9.]+)(?:\s*/\s*[0-9.]+)?(?:\\s*points)?", text)
        if score_match:
            score = score_match.group(1).replace('points', '').strip()
            logger.debug(f"Score extracted: {score}")
            
        score_explanation_match = re.search(r"Score Explanation:(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if score_explanation_match:
            score_explanation = score_explanation_match.group(1).strip()
            logger.debug("Score explanation extracted.")
        elif 'Score Explanation:' in text:
            se_idx = text.find('Score Explanation:')
            if se_idx != -1:
                end_indices_for_se = [m.start() for m in re.finditer(any_section_terminator_pattern, text[se_idx:])]
                end_idx_se_content = min(end_indices_for_se) + se_idx if end_indices_for_se else len(text)
                score_explanation = text[se_idx + len('Score Explanation:'):end_idx_se_content].strip()
                logger.debug("Score explanation (fallback) extracted.")

        feedback_match = re.search(r"Feedback:(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if feedback_match:
            feedback = feedback_match.group(1).strip()
            logger.debug("Feedback extracted.")
        elif 'Feedback:' in text:
            fb_idx = text.find('Feedback:')
            if fb_idx != -1:
                end_indices_for_fb = [m.start() for m in re.finditer(any_section_terminator_pattern, text[fb_idx:])]
                end_idx_fb_content = min(end_indices_for_fb) + fb_idx if end_indices_for_fb else len(text)
                feedback = text[fb_idx + len('Feedback:'):end_idx_fb_content].strip()
                logger.debug("Feedback (fallback) extracted.")

        logger.debug(f'score_explanation:\n{score_explanation}')
        logger.debug(f'feedback:\n{feedback}')

        return steps, feedback, score, score_explanation, original_question_content, student_answer_text, ai_answer_text, question_total_marks_from_text

    def extract_overall_summary(self, full_gpt_text):
        logger.debug("Extracting overall summary.")
        areas_of_improvement = ""
        achievements = ""

        achievements_pattern = r"(?:Overall\s+Achievements|Achievments):\s*(.*?)(?=(?:Overall\s+Areas\s+of\s+Improvement|Areas\s+of\s+Improvement|Question\s+\d+|Total\s+Marks\s+Obtained|Score:|TeacherFocusedTopics:|$))"
        aoi_pattern = r"(?:Overall\s+Areas\s+of\s+Improvement|Areas\s+of\s+Improvement):\s*(.*?)(?=(?:Overall\s+Achievements|Achievments|Question\s+\d+|Total\s+Marks\s+Obtained|Score:|TeacherFocusedTopics:|$))"

        achievements_match = re.search(achievements_pattern, full_gpt_text, re.DOTALL | re.IGNORECASE)
        if achievements_match:
            achievements = achievements_match.group(1).strip()
            temp_text_for_aoi = full_gpt_text[:achievements_match.start()] + full_gpt_text[achievements_match.end():]
            logger.debug("Achievements extracted.")
        else:
            temp_text_for_aoi = full_gpt_text
            logger.debug("No achievements found.")

        aoi_match = re.search(aoi_pattern, temp_text_for_aoi, re.DOTALL | re.IGNORECASE)
        if aoi_match:
            areas_of_improvement = aoi_match.group(1).strip()
            logger.debug("Areas of improvement extracted.")
        else:
            logger.debug("No areas of improvement found.")

        return areas_of_improvement, achievements

    def render_math_content(self, content_parts, title="Evaluation Content"):
        logger.debug(f"Rendering math content for '{title}'.")
        # Ensure matplotlib.pyplot as plt, textwrap, and BytesIO are imported if this method is used.
        # Also, Inches from docx.shared would be needed.
        fig, ax = plt.subplots(figsize=(12, 8))
        ax.axis('off')

        y_position = 1
        line_height = 0.08

        ax.set_title(title, fontsize=14, pad=30)
        y_position -= line_height * 2

        for label, content_text in content_parts:
            if y_position < line_height:
                logger.warning(f"Content for '{title}' truncated due to space constraints.")
                break

            if label: # For "Original Question:", "Student's Answer:", "Correct Answer/Solution:"
                ax.text(0.05, y_position, label,
                        fontsize=11, verticalalignment='top', wrap=True, fontweight='bold',
                        transform=ax.transAxes)
                y_position -= line_height * 1.5

            if content_text:
                # Split content_text into parts for text and LaTeX
                parts = re.split(r'(\$.*?\$)', content_text, flags=re.DOTALL) # Match single dollar for inline LaTeX
                
                current_x_position = 0.05
                current_line_height_factor = 0 # To track height of current line for wrapped text

                for part_idx, part in enumerate(parts):
                    if part.strip():
                        if part.startswith('$') and part.endswith('$'):
                            # LaTeX content
                            try:
                                # Create a temporary figure to render LaTeX and get its size
                                temp_fig = plt.figure(figsize=(6, 1))
                                temp_ax = temp_fig.add_subplot(111)
                                temp_ax.axis('off')
                                # Render the LaTeX string
                                temp_ax.text(0.5, 0.5, part, fontsize=12, verticalalignment='center', horizontalalignment='center', usetex=True)
                                temp_fig.canvas.draw()
                                temp_bbox = temp_ax.get_window_extent(renderer=temp_fig.canvas.get_renderer())
                                # Scale bbox height to our main figure's coordinates
                                scaled_height = temp_bbox.height / temp_fig.dpi / fig.get_size_inches()[1]
                                plt.close(temp_fig) # Close temporary figure

                                # Add to main figure
                                # Using AnnotationBbox to place the rendered LaTeX image
                                from matplotlib.offsetbox import AnnotationBbox, OffsetImage
                                
                                # Render LaTeX to a BytesIO buffer
                                latex_buffer = BytesIO()
                                temp_fig_latex = plt.figure(figsize=(6, 1))
                                temp_ax_latex = temp_fig_latex.add_subplot(111)
                                temp_ax_latex.axis('off')
                                temp_ax_latex.text(0.5, 0.5, part, fontsize=12, verticalalignment='center', horizontalalignment='center', usetex=True)
                                temp_fig_latex.savefig(latex_buffer, format='png', bbox_inches='tight', pad_inches=0.1, dpi=200)
                                plt.close(temp_fig_latex)
                                latex_buffer.seek(0)

                                imagebox = OffsetImage(plt.imread(latex_buffer), zoom=1) # Adjust zoom as needed
                                xy = (current_x_position + scaled_height/2, y_position - scaled_height/2) # approximate center
                                ab = AnnotationBbox(imagebox, xy,
                                                    xybox=(0,0),
                                                    xycoords='axes fraction',
                                                    boxcoords="offset points",
                                                    frameon=False)
                                ax.add_artist(ab)
                                current_line_height_factor = max(current_line_height_factor, scaled_height)
                                # This is a rough estimation for horizontal space. You'd need more sophisticated layout management for precise LaTeX sizing.
                                current_x_position += scaled_height * (fig.get_size_inches()[0] / fig.get_size_inches()[1]) * 0.5 # rough width increment
                                
                            except Exception as latex_err:
                                logger.warning(f"Could not render LaTeX '{part}': {latex_err}. Adding as plain text.")
                                wrapped_text = textwrap.fill(part, width=70)
                                text_obj = ax.text(current_x_position, y_position, wrapped_text,
                                                    fontsize=10, verticalalignment='top', wrap=True,
                                                    transform=ax.transAxes)
                                fig.canvas.draw()
                                renderer = fig.canvas.get_renderer()
                                bbox = text_obj.get_window_extent(renderer=renderer)
                                current_line_height_factor = max(current_line_height_factor, bbox.height / fig.dpi / fig.get_size_inches()[1])
                                current_x_position += bbox.width / fig.dpi / fig.get_size_inches()[0] # Increment x by actual width
                                if '\n' in wrapped_text: # If wrapped, reset x for next line
                                    current_x_position = 0.05
                                    y_position -= current_line_height_factor * line_height * (wrapped_text.count('\n') + 1)
                                    current_line_height_factor = 0 # reset
                        else:
                            # Regular text content
                            wrapped_text = textwrap.fill(part, width=70)
                            text_obj = ax.text(current_x_position, y_position, wrapped_text,
                                                fontsize=12, verticalalignment='top', wrap=True,
                                                transform=ax.transAxes)
                            fig.canvas.draw()
                            renderer = fig.canvas.get_renderer()
                            bbox = text_obj.get_window_extent(renderer=renderer)
                            current_line_height_factor = max(current_line_height_factor, bbox.height / fig.dpi / fig.get_size_inches()[1])
                            current_x_position += bbox.width / fig.dpi / fig.get_size_inches()[0] # Increment x by actual width
                            if '\n' in wrapped_text: # If wrapped, reset x for next line
                                current_x_position = 0.05
                                y_position -= current_line_height_factor * (wrapped_text.count('\n') + 1) # Adjust y based on wrapped lines
                                current_line_height_factor = 0 # reset

                # After processing all parts of content_text, move to the next "line" (or just below the tallest element)
                y_position -= current_line_height_factor * 1.75 if current_line_height_factor > 0 else line_height

        buffer = BytesIO()
        fig.savefig(buffer, format='png', bbox_inches='tight', pad_inches=0.2, dpi=200)
        plt.close(fig)
        buffer.seek(0)
        logger.debug(f"Math content for '{title}' rendered to PNG buffer.")
        return buffer
      
class ExcelTabNamesView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    @swagger_auto_schema(
        responses={
            200: openapi.Response("Successful retrieval of tab names", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'message': openapi.Schema(type=openapi.TYPE_STRING),
                    'tab_names': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                }
            )),
            500: openapi.Response("Internal Server Error", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={'error': openapi.Schema(type=openapi.TYPE_STRING)}
            )),
        }
    )
    def get(self, request, *args, **kwargs):
        """
        Retrieves all tab (sheet) names from the pre-configured Excel file.
        """
        if not os.path.exists(EXCEL_FILE_PATH):
            return Response(
                {"error": f"Excel file not found at configured path: {EXCEL_FILE_PATH}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        try:
            xls = pd.ExcelFile(EXCEL_FILE_PATH)
            tab_names = xls.sheet_names
            return Response(
                {
                    "tab_names": tab_names
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {"error": f"An error occurred while getting tab names: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ExcelTabDataView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    @swagger_auto_schema(
        operation_description="Retrieves data from a specific tab and a class column, including its corresponding description column, from the Excel file.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=["tab_name", "class_name"],
            properties={
                "tab_name": openapi.Schema(type=openapi.TYPE_STRING, description="The exact name of the tab (sheet) to retrieve data from."),
                "class_name": openapi.Schema(type=openapi.TYPE_STRING, description="The name of the class column to retrieve data from (e.g., 'Class 1').")
            }
        ),
        responses={
            200: openapi.Response("Successful retrieval of data", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'message': openapi.Schema(type=openapi.TYPE_STRING),
                    'data': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'value': openapi.Schema(type=openapi.TYPE_STRING, description='The value from the class column (e.g., "Algebra").'),
                                'description': openapi.Schema(type=openapi.TYPE_STRING, description='The corresponding description (e.g., "Introduction to basic algebraic concepts.").')
                            }
                        )
                    ),
                }
            )),
            400: openapi.Response("Bad Request", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={'error': openapi.Schema(type=openapi.TYPE_STRING)}
            )),
            500: openapi.Response("Internal Server Error", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={'error': openapi.Schema(type=openapi.TYPE_STRING)}
            )),
        }
    )
    def post(self, request, *args, **kwargs):
        """
        Retrieves data from a specific tab and column in the Excel file and returns it as a JSON array,
        filtering out records where 'class' or 'description' values are NaN or empty.
        """
        tab_name = request.data.get("tab_name")
        class_name = request.data.get("class_name") # e.g., "Class 1"

        print(f"tab_name: {tab_name}, class_name: {class_name}")

        if not tab_name or not class_name:
            return Response(
                {"error": "Both 'tab_name' and 'class_name' parameters are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not os.path.exists(EXCEL_FILE_PATH):
            return Response(
                {"error": f"Excel file not found at configured path: {EXCEL_FILE_PATH}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        try:
            df = pd.read_excel(EXCEL_FILE_PATH, sheet_name=tab_name)

            # Construct the name for the description column
            description_column_name = f"{class_name} Desc"
            print(f"Attempting to retrieve columns: '{class_name}' and '{description_column_name}'")

            df_records = []

            # Check if the main class_name column exists. If not, return an empty data list.
            if class_name not in df.columns:
                print(f"Class column '{class_name}' not found in sheet '{tab_name}'. Returning empty data.")
                return Response(
                    {
                        "message": f"Class column '{class_name}' not found. No data returned.",
                        "data": []
                    },
                    status=status.HTTP_200_OK
                )
            
            # Determine which columns to read
            columns_to_read = [class_name]
            has_description_column = description_column_name in df.columns
            if has_description_column:
                columns_to_read.append(description_column_name)
            else:
                print(f"WARNING: Description column '{description_column_name}' not found for '{class_name}'. Records will have empty descriptions.")

            # Iterate through rows and filter out NaNs/empty strings
            # Use .astype(str) to convert entire column to string before iterating to handle NaNs directly
            # Then apply strip() and check for non-empty.
            for index, row in df[columns_to_read].iterrows():
                # Get value, convert NaN to empty string and strip
                value = str(row[class_name]).strip()
                
                # Get description, convert NaN to empty string and strip
                description = ""
                if has_description_column:
                    description = str(row[description_column_name]).strip()
                
                # Only append if both value and description are non-empty
                # This directly addresses the "ignore NaNs and empty strings" for both
                if value and description: # <--- KEY CHANGE HERE: checks both value AND description
                    df_records.append({"value": value, "description": description})
                elif value and not has_description_column: # If description column doesn't exist, allow records with just value
                    df_records.append({"value": value, "description": ""})


            print(f"Successfully retrieved {len(df_records)} records for '{class_name}' after filtering NaNs/empty strings.")
            return Response(
                {
                    "message": f"Data for '{class_name}' and its description from tab '{tab_name}' retrieved successfully.",
                    "data": df_records
                },
                status=status.HTTP_200_OK
            )
        except ValueError as e:
            # Catches errors if sheet_name is not found by pandas
            return Response(
                {"error": f"Tab '{tab_name}' not found in the Excel file or other ValueError: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            # Catch any other unexpected errors
            import traceback
            traceback.print_exc() # Print full traceback for debugging
            return Response(
                {"error": f"An unexpected error occurred while processing data: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        

# Assuming all necessary imports are at the top of your actual views.py file
# e.g., os, re, datetime, BytesIO, urljoin, requests, uuid,
# APIView, Response, status, MultiPartParser, FormParser, swagger_auto_schema, openapi,
# docxDocument (from docx), fitz (PyMuPDF), config (from decouple), OpenAIHelper,
# logging (for logger), settings (from django.conf), traceback (for exception printing).

# logger is already defined and configured at the top of your provided code snippet.
# EXCEL_FILE_PATH is also defined.

class AnswerWithQuestionEvaluationView_without_matpolotlib(APIView):
    parser_classes = [MultiPartParser, FormParser]

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "question_file", openapi.IN_FORM,
                description="Upload a single question paper (PDF, JPG, PNG, DOCX). Required if 'question_paper_link' is not provided.",
                type=openapi.TYPE_FILE, required=False
            ),
            openapi.Parameter(
                "question_paper_link", openapi.IN_FORM,
                description="URL/path to a previously generated question paper. Required if 'question_file' is not uploaded.",
                type=openapi.TYPE_STRING, required=False
            ),
            openapi.Parameter(
                "files", openapi.IN_FORM,
                description="Upload multiple answer sheets (JPG, PNG, PDF, DOCX). "
                            "Each file's name should contain the student's roll number (e.g., 'S001.png').",
                type=openapi.TYPE_ARRAY, required=True, collection_format='multi',
                items=openapi.Items(type=openapi.TYPE_FILE)
            ),
            openapi.Parameter(
                "school_name", openapi.IN_FORM,
                description="Name of the school (e.g., School Sunshine High School)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "academic_year", openapi.IN_FORM,
                description="Academic Year (e.g., 2025-2026)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "class", openapi.IN_FORM,
                description="Class (e.g., 5, 10, 12)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "exam_type", openapi.IN_FORM,
                description="Type of examination (e.g., Unit_test1, Finals)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "subject", openapi.IN_FORM,
                description="Subject of the examination (e.g., Math, Science)",
                type=openapi.TYPE_STRING, required=True
            ),
            openapi.Parameter(
                "teacher_roll_number", openapi.IN_FORM,
                description="Roll number of the teacher (e.g., T001)",
                type=openapi.TYPE_STRING, required=True
            ),
        ],
        responses={
            200: openapi.Response("Successful evaluation", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'message': openapi.Schema(type=openapi.TYPE_STRING),
                    'successful_evaluations': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'roll_number': openapi.Schema(type=openapi.TYPE_STRING),
                                'analysis_result': openapi.Schema(type=openapi.TYPE_STRING),
                                'evaluation_report_content_latex': openapi.Schema(type=openapi.TYPE_STRING),
                                'evaluation_report_docx': openapi.Schema(
                                    type=openapi.TYPE_STRING, 
                                    description='URL to download the DOCX evaluation report',
                                    format='uri'
                                ),
                                'test_unique_id': openapi.Schema(type=openapi.TYPE_STRING),
                                'questions_inserted': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                            }
                        )
                    ),
                    'failed_evaluations': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'roll_number': openapi.Schema(type=openapi.TYPE_STRING),
                                'error': openapi.Schema(type=openapi.TYPE_STRING),
                            }
                        )
                    ),
                    'invalid_roll_numbers': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'file_name': openapi.Schema(type=openapi.TYPE_STRING),
                                'roll_number': openapi.Schema(type=openapi.TYPE_STRING),
                                'error': openapi.Schema(type=openapi.TYPE_STRING),
                            }
                        )
                    ),
                    'evaluation_summary': openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'does_not_exist_files': openapi.Schema(
                                type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                            'already_evaluated_files': openapi.Schema(
                                type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                            'evaluated_now_files': openapi.Schema(
                                type=openapi.TYPE_ARRAY,
                                items=openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'file_name': openapi.Schema(type=openapi.TYPE_STRING),
                                        'evaluation_report_content_latex': openapi.Schema(type=openapi.TYPE_STRING), # Updated
                                        'roll_number': openapi.Schema(type=openapi.TYPE_STRING),
                                    }
                                )
                            ),
                            'failed_evaluations': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT))
                        }
                    )
                }
            )),
            400: openapi.Response("Bad Request", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={'error': openapi.Schema(type=openapi.TYPE_STRING)}
            )),
            500: openapi.Response("Internal Server Error", openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={'error': openapi.Schema(type=openapi.TYPE_STRING)}
            )),
        }
    )
    def post(self, request):
        logger.info("AnswerWithQuestionEvaluationView class activated.")

        school_name = request.data.get("school_name")
        academic_year = request.data.get("academic_year")
        selected_class = request.data.get("class")
        selected_exam = request.data.get("exam_type")
        selected_subject = request.data.get("subject")
        teacher_roll_number = request.data.get("teacher_roll_number")

        logger.info(f'Received parameters: school_name={school_name}, academic_year={academic_year}, '
                               f'selected_class={selected_class}, selected_exam={selected_exam}, '
                               f'selected_subject={selected_subject}, teacher_roll_number={teacher_roll_number}')

        if not all([school_name, academic_year, selected_class, selected_exam, selected_subject, teacher_roll_number]):
            logger.warning("Missing required parameters for evaluation.")
            return Response(
                {"error": "All required parameters (school_name, academic year, class, examination type, subject, teacher_roll_number) are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        question_file_uploaded = request.FILES.get("question_file")
        question_paper_link = request.data.get("question_paper_link")
        logger.debug(f"question_file_uploaded: {question_file_uploaded}")
        logger.debug(f"question_paper_link: {question_paper_link}")

        if not question_file_uploaded and not question_paper_link:
            logger.warning("Neither 'question_file' nor 'question_paper_link' was provided.")
            return Response(
                {"error": "Either 'question_file' (uploaded file) or 'question_paper_link' (path to existing file) must be provided."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if question_file_uploaded and question_paper_link:
            logger.warning("Both 'question_file' and 'question_paper_link' were provided. Cannot proceed.")
            return Response(
                {"error": "Cannot provide both 'question_file' and 'question_paper_link'. Please choose only one."},
                status=status.HTTP_400_BAD_REQUEST
            )

        uploaded_files = request.FILES.getlist("files")
        if not uploaded_files:
            logger.warning("No answer sheet files ('files') were provided.")
            return Response(
                {"error": "At least one answer sheet file ('files') is required."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        valid_extensions = (".jpg", ".jpeg", ".png", ".pdf", ".docx")

        temp_question_path = None
        question_file_extension = None
        
        if question_file_uploaded:
            if not question_file_uploaded.name.lower().endswith(valid_extensions):
                logger.error(f"Unsupported file type for uploaded question paper: .{question_file_uploaded.name.split('.')[-1]}")
                return Response(
                    {"error": f"Unsupported file type for uploaded question paper: .{question_file_uploaded.name.split('.')[-1]}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            question_file_extension = question_file_uploaded.name.lower().split('.')[-1]
        elif question_paper_link:
            parsed_url = requests.utils.urlparse(question_paper_link)
            path_in_url = parsed_url.path
            
            if settings.MEDIA_URL and path_in_url.startswith(settings.MEDIA_URL):
                relative_path_from_media = path_in_url[len(settings.MEDIA_URL):]
                temp_question_path = os.path.join(settings.MEDIA_ROOT, relative_path_from_media)
                logger.debug(f"Constructed local question path from link: {temp_question_path}")
            else:
                logger.warning(f"Question paper link '{question_paper_link}' does not start with MEDIA_URL '{settings.MEDIA_URL}'. Attempting to use as relative to MEDIA_ROOT.")
                temp_question_path = os.path.join(settings.MEDIA_ROOT, path_in_url.lstrip('/'))
                logger.debug(f"Attempting local path: {temp_question_path}")

            if not os.path.exists(temp_question_path):
                logger.error(f"Question paper file not found on server at the provided link/path: {question_paper_link}")
                return Response(
                    {"error": f"Question paper file not found on server at the provided link/path: {question_paper_link}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            question_file_extension = temp_question_path.lower().split('.')[-1]
            if not question_file_extension in [ext.lstrip('.') for ext in valid_extensions]:
                logger.error(f"Unsupported file type for linked question paper: .{question_file_extension}")
                return Response(
                    {"error": f"Unsupported file type for linked question paper: .{question_file_extension}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

        for ans_file in uploaded_files:
            if not ans_file.name.lower().endswith(valid_extensions):
                logger.error(f"Unsupported file type for answer sheet {ans_file.name}: .{ans_file.name.split('.')[-1]}")
                return Response(
                    {"error": f"Unsupported file type for answer sheet {ans_file.name}: .{ans_file.name.split('.')[-1]}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

        successful_evaluations = []
        failed_evaluations = []
        invalid_roll_numbers = [] # This list will be for truly unparsable filenames or other generic data issues.
        
        does_not_exist_files = [] # For students not found in DB
        already_evaluated_files = []
        evaluated_now_files = []

        try:
            base_path = os.path.join(settings.MEDIA_ROOT, "temp")
            os.makedirs(base_path, exist_ok=True)
            logger.info(f"Temporary directory created at: {base_path}")
            
            if question_file_uploaded:
                temp_question_path = os.path.join(base_path, question_file_uploaded.name)
                with open(temp_question_path, "wb") as f1:
                    for chunk in question_file_uploaded.chunks():
                        f1.write(chunk)
                logger.info(f"Temporary uploaded question file saved at: {temp_question_path}")
            
            current_question_source_path = temp_question_path
            
            question_ai_input_data = {'image_buffers': [], 'text_content': ''}
            # Use original_question_file_info to store information about the original file type
            original_question_file_info = {'type': question_file_extension, 'path': current_question_source_path}

            if question_file_extension in ["jpg", "jpeg", "png"]:
                with open(current_question_source_path, "rb") as f:
                    question_ai_input_data['image_buffers'].append(BytesIO(f.read()))
                logger.info(f"Question file identified as image: {current_question_source_path}")
            elif question_file_extension == "pdf":
                logger.info("Processing question PDF...")
                if fitz:
                    q_img_buffers, q_text = self._process_pdf_to_images_and_text(current_question_source_path)
                    question_ai_input_data['image_buffers'] = q_img_buffers
                    question_ai_input_data['text_content'] = q_text
                    logger.info("Question PDF processed successfully.")
                else:
                    logger.error("PyMuPDF (fitz) is required for PDF processing but not installed.")
                    raise ImportError("PyMuPDF (fitz) is required for PDF processing but not installed.")
            elif question_file_extension == "docx":
                logger.info("Processing question DOCX...")
                if docxDocument: # Using docxDocument as provided in imports
                    q_text = self._process_docx_to_text(current_question_source_path)
                    question_ai_input_data['text_content'] = q_text
                    original_question_file_info['content'] = q_text # Store DOCX text if processed
                    logger.info("Question DOCX processed successfully.")
                else:
                    logger.error("python-docx is required for DOCX processing but not installed.")
                    raise ImportError("python-docx is required for DOCX processing but not installed.")

            if not (question_ai_input_data['image_buffers'] or question_ai_input_data['text_content']):
                logger.error("Failed to process question file for AI analysis. Ensure file is valid and contains content.")
                raise ValueError("Failed to process question file for AI analysis. Ensure file is valid and contains content.")

            ai_helper = OpenAIHelper() # Assuming OpenAIHelper is correctly imported and available
            SC_DB_URL = config('SC_DB_URL') # Assuming decouple.config is available
            if not SC_DB_URL:
                logger.critical("SC_DB_URL environment variable is not configured.")
                return Response(
                    {"error": "Server configuration error: Database URL is not set."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

            for uploaded_file in uploaded_files:
                temp_answer_path = None
                roll_number = None
                student_section = None
                
                try: # Outer try-block for individual answer sheet processing
                    temp_answer_path = os.path.join(base_path, uploaded_file.name)
                    with open(temp_answer_path, "wb") as f2:
                        for chunk in uploaded_file.chunks():
                            f2.write(chunk)
                    logger.info(f"Temporary answer file saved at: {temp_answer_path}")

                    file_name_without_extension = os.path.splitext(uploaded_file.name)[0]
                    file_name_without_extension_cleaned = file_name_without_extension.strip()
                    roll_number_match = re.search(r'([a-zA-Z0-9]+)$', file_name_without_extension_cleaned) # Apply regex to the cleaned string
                    if roll_number_match:
                        roll_number = roll_number_match.group(1)
                        logger.debug(f"Extracted roll number: {roll_number} from {uploaded_file.name}")
                    else:
                        logger.warning(f"Could not extract roll number from filename: {uploaded_file.name}")
                        invalid_roll_numbers.append({
                            "file_name": uploaded_file.name,
                            "roll_number": "N/A",
                            "error": f"Could not extract roll number from filename: {uploaded_file.name}. Please ensure filename contains roll number (e.g., 'Sheet_S123.pdf')."
                        })
                        continue # Skip to next file
                    
                    # Make section retrieval optional with a default section
                    student_section = 'A'  # Default section if DB is not available
                    skip_db_check = request.data.get('skip_db_check', 'false').lower() == 'true'
                    
                    if not skip_db_check:
                        try:
                            get_section_url = urljoin(SC_DB_URL, "api/get-section-of-roll-number/")
                            section_payload = {
                                "target_school_db_name": "School_" + school_name.replace(" ", "_"),
                                "roll_number": roll_number,
                                "class": selected_class,
                            }
                            logger.info(f"Fetching section for roll number {roll_number} from {get_section_url}")
                            
                            section_response = requests.post(get_section_url, json=section_payload, timeout=10)
                            section_response.raise_for_status()
                            section_data = section_response.json()
                            db_section = section_data.get('section')
                            if db_section:
                                student_section = db_section
                                logger.info(f"Retrieved section for {roll_number}: {student_section}")
                            else:
                                logger.warning(f"Section not found for {roll_number}, using default section {student_section}")
                                
                        except Exception as e:
                            logger.warning(f"Failed to fetch section for {roll_number} from DB, using default section {student_section}. Error: {str(e)}")
                    else:
                        logger.info(f"Skipping DB check for {roll_number}, using default section {student_section}")
                        
                    logger.info(f"Using section for {roll_number}: {student_section}")
                    
                    if not student_section:
                        logger.warning(f"Section not found for roll number {roll_number} in the database (API response missing section).")
                        does_not_exist_files.append(uploaded_file.name)
                        invalid_roll_numbers.append({
                                "file_name": uploaded_file.name,
                                "roll_number": roll_number,
                                "error": "Student section could not be determined from the database response."
                            })

                        continue # Skip to next file
                        logger.info(f"Retrieved section for {roll_number}: {student_section}")

                except requests.exceptions.HTTPError as http_err:
                    if http_err.response.status_code == 404:
                        logger.warning(f"Student roll number {roll_number} does not exist in the database for the given class/section (404 Not Found).")
                        does_not_exist_files.append(uploaded_file.name)
                        invalid_roll_numbers.append({
                            "file_name": uploaded_file.name,
                                "roll_number": roll_number,
                                "error": "Student roll number not found in the database for the given class/section."
                            })
                        continue # Skip to next file
                    else:
                        # Re-raise other HTTP errors to be caught by outer RequestException
                        raise # This re-raises to the `except requests.exceptions.RequestException as e:` block below
                except requests.exceptions.RequestException as db_req_err:
                    logger.error(f"Failed to retrieve section for {roll_number} from DB (network/timeout error): {db_req_err}", exc_info=True)
                    failed_evaluations.append({
                        "roll_number": roll_number,
                        "error": f"Failed to retrieve student section from database: {str(db_req_err)}"
                    })
                    continue # Skip to next file


                    # --- Continue with existing logic for evaluation if student_section is valid ---

                    answer_file_extension = uploaded_file.name.lower().split('.')[-1]
                    answer_ai_input_data = {'image_buffers': [], 'text_content': ''}
                    # Use original_answer_file_info to store information about the original file type
                    original_answer_file_info = {'type': answer_file_extension, 'path': temp_answer_path}

                    if answer_file_extension in ["jpg", "jpeg", "png"]:
                        with open(temp_answer_path, "rb") as f:
                            answer_ai_input_data['image_buffers'].append(BytesIO(f.read()))
                        logger.info(f"Answer file identified as image: {temp_answer_path}")
                    elif answer_file_extension == "pdf":
                        logger.info("Processing answer PDF...")
                        if fitz:
                            a_img_buffers, a_text = self._process_pdf_to_images_and_text(temp_answer_path)
                            answer_ai_input_data['image_buffers'] = a_img_buffers
                            answer_ai_input_data['text_content'] = a_text
                            logger.info("Answer PDF processed successfully.")
                        else:
                            logger.error("PyMuPDF (fitz) is required for PDF processing but not installed.")
                            failed_evaluations.append({
                                "roll_number": roll_number,
                                "error": "Server configuration error: PyMuPDF (PDF library) not installed."
                            })
                            continue
                    elif answer_file_extension == "docx":
                        logger.info("Processing answer DOCX...")
                        if docxDocument:
                            a_text = self._process_docx_to_text(temp_answer_path)
                            answer_ai_input_data['text_content'] = a_text
                            original_answer_file_info['content'] = a_text # Store DOCX text if processed
                            logger.info("Answer DOCX processed successfully.")
                        else:
                            logger.error("python-docx is required for DOCX processing but not installed.")
                            failed_evaluations.append({
                                "roll_number": roll_number,
                                "error": "Server configuration error: python-docx (DOCX library) not installed."
                            })
                            continue

                    if not (answer_ai_input_data['image_buffers'] or answer_ai_input_data['text_content']):
                        logger.error("Failed to process answer file for AI analysis. Ensure file is valid and contains content.")
                        failed_evaluations.append({
                            "roll_number": roll_number,
                            "error": "Failed to extract content for AI analysis. Ensure file is valid and contains content."
                        })
                        continue

                    target_school_db_name = "School_" + school_name.replace(" ", "_")
                    test_name = selected_exam.lower()

                    evaluation_check_endpoint = urljoin(SC_DB_URL, "api/student-evaluation/")
                    evaluation_check_payload = {
                        "target_school_db_name": target_school_db_name,
                        "test_name": test_name,
                        "roll_number": roll_number,
                        "subject": selected_subject,
                        "class" : selected_class,
                        "section" : student_section
                    }
                    logger.info(f"Checking evaluation status for {roll_number} from {evaluation_check_endpoint} with payload {evaluation_check_payload}")

                    response = requests.post(evaluation_check_endpoint, json=evaluation_check_payload, timeout=10)
                    response.raise_for_status()
                    api_response_json = response.json()
                    logger.info(f"Evaluation API call successful: {api_response_json}")

                    api_status = api_response_json.get('status')
                    student_info = api_response_json.get('student_info')
                    api_status_name = student_info.get('name') if student_info else None
                    
                    if api_status == "evaluated":
                        logger.info(f"Student {roll_number} is already evaluated. Skipping re-evaluation.")
                        successful_evaluations.append({
                            "roll_number": roll_number,
                            "message": "The evaluation is already done. Please check the report section."
                        })
                        already_evaluated_files.append(uploaded_file.name)
                        continue
                    elif api_status == "does_not_exist":
                        logger.warning(f"Student roll number {roll_number} does not exist in the database for the given class/section (from student-evaluation API).")
                        does_not_exist_files.append(uploaded_file.name)
                        invalid_roll_numbers.append({
                            "file_name": uploaded_file.name,
                            "roll_number": roll_number,
                            "error": "Student roll number not found in the database for the given class/section."
                        })
                        continue
                    elif api_status == "needs_evaluation":
                        logger.info(f"Status for {roll_number} is 'needs_evaluation', proceeding with evaluation.")
                        
                        analysis_result = ai_helper.analyze_question_answer_pair_ai(
                            question_path=question_ai_input_data,
                            answer_path=answer_ai_input_data
                        )
                        logger.info(f"AI analysis completed for {roll_number}.")

                        student_total_marks_from_ai = 0.0
                        overall_total_marks_from_ai = 0.0
                        student_marks_match = re.search(r"Student Total Marks:\s*([0-9.]+)\s*/\s*([0-9.]+)", analysis_result)
                        if student_marks_match:
                            try:
                                student_total_marks_from_ai = float(student_marks_match.group(1).strip())
                                overall_total_marks_from_ai = float(student_marks_match.group(2).strip())
                                logger.debug(f"Extracted Student Total Marks: {student_total_marks_from_ai}, Overall Total Marks: {overall_total_marks_from_ai}")
                            except ValueError:
                                logger.warning("Could not parse student or overall total marks from AI. Defaulting to 0.")
                        elif re.search(r"Total Marks:\s*([0-9.]+)", analysis_result):
                            try:
                                overall_total_marks_from_ai = float(re.search(r"Total Marks:\s*([0-9.]+)", analysis_result).group(1).strip())
                                logger.debug(f"Extracted Overall Total Marks (fallback): {overall_total_marks_from_ai}")
                            except ValueError:
                                logger.warning("Could not parse Total Marks from AI output. Defaulting to 0.")
                                
                        teacher_focused_topics = ""
                        teacher_focused_topics_match = re.search(r"TeacherFocusedTopics:\s*(.*?)(?:\n|$)", analysis_result)
                        if teacher_focused_topics_match:
                            teacher_focused_topics = teacher_focused_topics_match.group(1).strip()
                            logger.debug(f"Extracted TeacherFocusedTopics: {teacher_focused_topics}")


                        report_content_latex, student_total_marks_for_report, overall_areas_of_improvement, overall_achievements, parsed_questions_with_marks = self._generate_evaluation_report_content(
                            analysis_result, original_question_file_info, original_answer_file_info, # Pass file info
                            academic_year, selected_class, student_section, selected_exam, selected_subject
                        )
                        logger.info(f"Evaluation report content generated for {roll_number}.")

                        formatted_school_db_name_updated = 'School_' + school_name.replace(" ", "_")
                        snake_case_exam_name = selected_exam.lower()

                        create_table_payload = {
                            "target_school_db_name": formatted_school_db_name_updated,
                            "test_name": snake_case_exam_name,
                            "subject": selected_subject
                        }
                        create_table_url = urljoin(SC_DB_URL, "api/student-table-creation/")
                        logger.info(f"Calling create_table_url: {create_table_url} with payload: {create_table_payload}")
                        try:
                            create_table_response = requests.post(create_table_url, json=create_table_payload, timeout=10)
                            create_table_response.raise_for_status()
                            logger.info(f"Table creation successful: {create_table_response.json()}")
                        except requests.exceptions.Timeout:
                            logger.error("Error: student-table-creation/ request timed out.")
                        except requests.exceptions.RequestException as req_err:
                            logger.error(f"Error calling student-table-creation/: {req_err}")
                        except Exception as e:
                            logger.exception(f"Unexpected error during table creation: {e}")

                        insert_data_payload = {
                            "db_name": formatted_school_db_name_updated,
                            "test_name": snake_case_exam_name,
                            "name": api_status_name,
                            "roll_number": roll_number,
                            "class": selected_class,
                            "section": student_section,
                            "subject": selected_subject,
                            "academic_year":academic_year,
                            "total_marks": overall_total_marks_from_ai,
                            "student_marks": student_total_marks_from_ai,
                            "evaluation_report_link": report_content_latex, # Updated: send LaTeX content
                            "improvements":overall_areas_of_improvement,
                            "achievements":overall_achievements
                        }
                        
                        insert_data_url = urljoin(SC_DB_URL, "api/insert-test-data/")
                        logger.info(f"Calling insert_data_url: {insert_data_url} with payload (excluding full evaluation_report_content_latex for brevity):")

                        inserted_test_unique_id = None
                        questions_inserted_successfully = False

                        try:
                            logger.debug("Attempting to insert test data.")
                            insert_data_response = requests.post(insert_data_url, json=insert_data_payload, timeout=10)
                            insert_data_response.raise_for_status()
                            insert_response_json = insert_data_response.json()
                            logger.info(f"Insert test data successful: {insert_response_json}")
                            inserted_test_unique_id = insert_response_json.get('unique_id')

                            if inserted_test_unique_id and parsed_questions_with_marks:
                                logger.info("In test paper question entry section.")
                                insert_questions_url = urljoin(SC_DB_URL, "api/insert-test-questions/")
                                insert_questions_payload = {
                                    "test_unique_id": inserted_test_unique_id,
                                    "expected_total_marks": sum(q['marks'] for q in parsed_questions_with_marks),
                                    "questions_data": parsed_questions_with_marks
                                }
                                logger.debug(f'insert_questions_payload: {insert_questions_payload}')
                                logger.info(f"Calling insert_questions_url: {insert_questions_url} with payload (excluding full questions_data for brevity): {{'test_unique_id': '{inserted_test_unique_id}', 'expected_total_marks': {insert_questions_payload['expected_total_marks']}, 'num_questions': {len(parsed_questions_with_marks)}}}")
                                
                                questions_response = requests.post(insert_questions_url, json=insert_questions_payload, timeout=20)
                                questions_response.raise_for_status()
                                logger.info(f"Questions insertion successful: {questions_response.json()}")
                                questions_inserted_successfully = True
                            elif not parsed_questions_with_marks:
                                logger.warning(f"No questions parsed from AI output for {roll_number}, skipping questions insertion.")
                                questions_inserted_successfully = False
                            else:
                                logger.warning(f"No unique_id obtained for {roll_number}, skipping questions insertion.")
                                questions_inserted_successfully = False

                        except requests.exceptions.Timeout:
                            logger.error("Error: api/insert-test-data/ or api/insert-test-questions/ request timed out.")
                            failed_evaluations.append({
                                "roll_number": roll_number,
                                "error": "Database insert (main or questions) timed out. Data might be incomplete."
                            })
                            continue
                        except requests.exceptions.RequestException as req_err:
                            error_details = req_err.response.text if req_err.response else str(req_err)
                            logger.error(f"Error calling database insert/questions API: {error_details}")
                            failed_evaluations.append({
                                "roll_number": roll_number,
                                "error": f"Failed to insert test data or questions into DB: {error_details}"
                            })
                            continue
                        except Exception as e:
                            logger.exception(f"Unexpected error during data insertion: {e}")
                            failed_evaluations.append({
                                "roll_number": roll_number,
                                "error": f"Unexpected error during database operations: {str(e)}"
                            })
                            continue
                        
                        if teacher_focused_topics:
                            teacher_topic_focus_url = urljoin(SC_DB_URL, "api/teacher-topic-focus-data/")
                            teacher_topic_payload = {
                                "school_name": school_name,
                                "subject": selected_subject,
                                "target_exam_date": datetime.now().strftime("%Y-%m-%d"),
                                "academic_year": academic_year,
                                "class": selected_class,
                                "exam_type": selected_exam,
                                "teacher_roll_number": teacher_roll_number,
                                "topics_to_be_focused": teacher_focused_topics
                            }
                            logger.info(f"Calling teacher_topic_focus_url: {teacher_topic_focus_url} with payload: {teacher_topic_payload}")
                            try:
                                topic_focus_response = requests.post(teacher_topic_focus_url, json=teacher_topic_payload, timeout=10) # Fixed to use json=payload
                                topic_focus_response.raise_for_status()
                                logger.info(f"Teacher topic focus data insertion successful: {topic_focus_response.json()}")
                            except requests.exceptions.Timeout:
                                logger.error("Error: teacher-topic-focus-data/ request timed out.")
                            except requests.exceptions.RequestException as req_err:
                                logger.error(f"Error calling teacher-topic-focus-data/: {req_err}")
                            except Exception as e:
                                logger.exception(f"Unexpected error during teacher topic focus data insertion: {e}")

                            # Generate the DOCX report
                            docx_report_path = None
                            docx_report_url = None
                            try:
                                docx_report_path = self._generate_docx_evaluation_report(
                                    analysis_result,
                                    original_question_file_info,
                                    original_answer_file_info,
                                    academic_year,
                                    selected_class,
                                    student_section,
                                    selected_exam,
                                    selected_subject
                                )
                                
                                if docx_report_path and os.path.exists(docx_report_path):
                                    docx_report_url = f"{settings.BASE_URL.rstrip('/')}/{docx_report_path.replace(settings.MEDIA_ROOT, settings.MEDIA_URL).lstrip('/')}"
                                    logger.info(f"DOCX report generated successfully at: {docx_report_path}")
                                    logger.info(f"DOCX report URL: {docx_report_url}")
                                else:
                                    logger.error("Failed to generate DOCX report or file not found")
                            except Exception as e:
                                logger.error(f"Error generating DOCX report: {e}", exc_info=True)

                            # Add evaluation results to the successful evaluations list
                            successful_evaluations.append({
                                "roll_number": roll_number,
                                "analysis_result": analysis_result,
                                "evaluation_report_content_latex": report_content_latex,
                                "evaluation_report_docx": docx_report_path,
                                "evaluation_report_docx_url": docx_report_url,
                                "test_unique_id": inserted_test_unique_id,
                                "questions_inserted": questions_inserted_successfully,
                            })
                            
                            # Add to evaluated files list
                            evaluated_now_files.append({
                                'file_name': uploaded_file.name,
                                'evaluation_report_content_latex': report_content_latex,
                                'evaluation_report_docx': docx_report_path,
                                'evaluation_report_docx_url': docx_report_url,
                                'roll_number': roll_number,
                        })

                    else: # Catch-all for unexpected api_status from student-evaluation
                        logger.error(f"Unexpected status '{api_status}' from student-evaluation API for {roll_number}: {api_response_json}")
                        failed_evaluations.append({
                            "roll_number": roll_number,
                            "error": f"Unexpected status from student-evaluation API: {api_status}",
                            "details": api_response_json
                        })
                        continue

                except requests.exceptions.RequestException as e: # Catch network/API errors (excluding specifically handled 404s for student-section)
                    logger.error(f"Error communicating with external API for {uploaded_file.name}: {e}", exc_info=True)
                    failed_evaluations.append({
                        "roll_number": roll_number if roll_number else uploaded_file.name,
                        "error": f"Error communicating with external API for {uploaded_file.name}: {str(e)}"
                    })
                except ValueError as e: # Catch general ValueError (e.g., from initial roll number extraction if not handled above)
                    logger.warning(f"File name or data parsing error for {uploaded_file.name}: {e}", exc_info=True)
                    invalid_roll_numbers.append({
                        "file_name": uploaded_file.name,
                        "roll_number": roll_number if roll_number else "N/A",
                        "error": f"File name or data parsing error for {uploaded_file.name}: {str(e)}"
                    })
                except ImportError as e: # Catch missing library errors
                    logger.error(f"Required library for file processing is missing for {uploaded_file.name}: {e}", exc_info=True)
                    failed_evaluations.append({
                        "roll_number": roll_number if roll_number else uploaded_file.name,
                        "error": f"Required library for file processing is missing for {uploaded_file.name}: {str(e)}"
                    })
                except Exception as e: # General catch-all for any other unexpected errors during single file processing
                    logger.exception(f"An internal server error occurred during processing {uploaded_file.name}: {e}")
                    failed_evaluations.append({
                        "roll_number": roll_number if roll_number else uploaded_file.name,
                        "error": f"An internal server error occurred during processing {uploaded_file.name}: {str(e)}"
                    })
                finally:
                    if temp_answer_path and os.path.exists(temp_answer_path):
                        os.remove(temp_answer_path)
                        logger.debug(f"Cleaned up temporary answer file: {temp_answer_path}")

        except Exception as e: # Outer-most catch for critical errors in batch setup/question file processing
            logger.critical(f"An unexpected error occurred during initial file processing or batch setup: {e}", exc_info=True)
            return Response(
                {"error": f"An unexpected error occurred during initial file processing or batch setup: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        finally:
            if question_file_uploaded and temp_question_path and os.path.exists(temp_question_path):
                os.remove(temp_question_path)
                logger.debug(f"Cleaned up temporary uploaded question file: {temp_question_path}")
            elif not question_file_uploaded and temp_question_path:
                logger.debug(f"Question file was from a link, not deleting original source: {temp_question_path}")


        logger.info("Batch evaluation process completed for all files.")
        
        # Return DOCX file instead of JSON
        if successful_evaluations and successful_evaluations[0].get('docx_file'):
            docx_path = successful_evaluations[0]['docx_file']
            if os.path.exists(docx_path):
                with open(docx_path, 'rb') as f:
                    response = Response(f.read(), content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
                    response['Content-Disposition'] = f'attachment; filename="{os.path.basename(docx_path)}"'
                    return response
            else:
                return Response(
                    {"error": "DOCX file not found after generation"}, 
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

        # Fallback to JSON if no DOCX generated
        return Response({
            "error": "No DOCX file generated",
            "successful_evaluations": successful_evaluations,
            "failed_evaluations": failed_evaluations,
            "invalid_roll_numbers": invalid_roll_numbers,
            "evaluation_summary": {
                "does_not_exist_files": does_not_exist_files,
                "already_evaluated_files": already_evaluated_files,
                "evaluated_now_files": evaluated_now_files,
                "failed_evaluations": failed_evaluations
            },
        }, status=status.HTTP_400_BAD_REQUEST)

    def _process_pdf_to_images_and_text(self, pdf_path):
        logger.debug(f"Attempting to process PDF: {pdf_path}")
        # Requires 'fitz' (PyMuPDF)
        image_buffers = []
        extracted_text = ""
        try:
            doc = fitz.open(pdf_path)
            for page_num in range(doc.page_count):
                page = doc.load_page(page_num)
                pix = page.get_pixmap()
                img_data = pix.pil_tobytes(format="png") # Assumes Pillow is installed (often comes with fitz)
                img_buffer = BytesIO(img_data)
                img_buffer.seek(0)
                image_buffers.append(img_buffer)
                extracted_text += page.get_text() + "\n"
            doc.close()
            logger.debug(f"Successfully processed PDF: {pdf_path}, extracted {len(image_buffers)} pages and text.")
        except Exception as e:
            logger.exception(f"Error processing PDF: {pdf_path}. Error: {e}")
            raise
        return image_buffers, extracted_text

    def _process_docx_to_text(self, docx_path):
        logger.debug(f"Attempting to process DOCX: {docx_path}")
        # Requires 'docxDocument' (python-docx)
        full_text = []
        try:
            doc = docxDocument(docx_path)
            for para in doc.paragraphs:
                full_text.append(para.text)
            logger.debug(f"Successfully processed DOCX: {docx_path}, extracted text content.")
        except Exception as e:
            logger.exception(f"Error processing DOCX: {docx_path}. Error: {e}")
            raise
        return "\n".join(full_text)

    def _generate_docx_evaluation_report(self, text, original_question_file_info, original_answer_file_info, academic_year, selected_class, selected_section, selected_exam, selected_subject):
        """Generate a comprehensive DOCX evaluation report with questions, answers, and evaluations."""
        from docx import Document
        from docx.shared import Pt, Inches, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
        from docx.oxml.ns import qn
        from docx.oxml import OxmlElement
        import io
        import re
        
        def add_section_heading(doc, text, level=1):
            """Add a styled section heading."""
            heading = doc.add_heading(level=level)
            run = heading.add_run(text)
            run.font.name = 'Calibri'
            run.font.size = Pt(14 if level == 1 else 12)
            run.font.bold = True
            if level == 1:
                run.font.color.rgb = RGBColor(0, 51, 102)  # Dark blue
                heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
            return heading
        
        # Create a new document with proper margins
        doc = Document()
        
        # Set page margins
        section = doc.sections[0]
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)
        
        # Set default font
        style = doc.styles['Normal']
        style.font.name = 'Calibri'
        style.font.size = Pt(11)
        style.paragraph_format.space_after = Pt(8)
        
        # Add title with formatting
        title = add_section_heading(doc, 'Detailed Evaluation Report', level=1)
        
        # Add metadata in a table for better formatting
        table = doc.add_table(rows=1, cols=2)
        table.style = 'Table Grid'
        table.autofit = False
        
        # Set column widths
        col1 = table.columns[0].width = Inches(1.5)
        col2 = table.columns[1].width = Inches(5.0)
        
        def add_metadata_row(label, value):
            """Helper to add a metadata row."""
            row = table.add_row().cells
            row[0].text = label
            row[0].paragraphs[0].runs[0].bold = True
            row[1].text = str(value)
            
        # Add metadata rows
        add_metadata_row('Academic Year:', academic_year)
        add_metadata_row('Class:', selected_class)
        add_metadata_row('Section:', selected_section)
        add_metadata_row('Examination:', selected_exam)
        add_metadata_row('Subject:', selected_subject)
        add_metadata_row('Date:', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        
        # Add space after metadata
        doc.add_paragraph()
        
        # Add score summary section
        add_section_heading(doc, 'Evaluation Summary', level=2)
        
        def add_formatted_text(doc, text, bold=False, color=None, indent=0):
            """Helper to add formatted text."""
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.2 * indent)
            run = p.add_run(text)
            run.bold = bold
            if color:
                run.font.color.rgb = color
            return p
            
        try:
            # Extract overall summaries and marks
            overall_areas_of_improvement, overall_achievements = self.extract_overall_summary(text)
            
            # Extract scores
            student_total_marks_pattern = r"Student Total Marks:\s*([0-9.]+)\s*/\s*([0-9.]+)"
            student_total_match = re.search(student_total_marks_pattern, text)
            
            if student_total_match:
                student_score = float(student_total_match.group(1).strip())
                max_score = float(student_total_match.group(2).strip())
                percentage = (student_score / max_score) * 100
                
                # Add score with color coding
                score_heading = doc.add_heading(level=2)
                score_run = score_heading.add_run(f"Overall Score: {student_score}/{max_score} ({percentage:.1f}%)")
                score_run.bold = True
                score_run.font.size = Pt(14)
                
                # Set color based on percentage
                if percentage >= 70:
                    score_run.font.color.rgb = RGBColor(0, 128, 0)  # Green
                elif percentage >= 40:
                    score_run.font.color.rgb = RGBColor(255, 140, 0)  # Orange
                else:
                    score_run.font.color.rgb = RGBColor(255, 0, 0)  # Red
            
            # Add overall feedback in a formatted box
            if overall_achievements or overall_areas_of_improvement:
                doc.add_paragraph()
                add_section_heading(doc, 'Detailed Feedback', level=3)
                
                if overall_achievements:
                    p = doc.add_paragraph()
                    p.paragraph_format.left_indent = Inches(0.2)
                    run = p.add_run("✅ Achievements:\n")
                    run.bold = True
                    run.font.color.rgb = RGBColor(0, 100, 0)  # Dark green
                    p.add_run(overall_achievements)
                
                if overall_areas_of_improvement:
                    p = doc.add_paragraph()
                    p.paragraph_format.left_indent = Inches(0.2)
                    run = p.add_run("📝 Areas for Improvement:\n")
                    run.bold = True
                    run.font.color.rgb = RGBColor(200, 0, 0)  # Dark red
                    p.add_run(overall_areas_of_improvement)
                
                doc.add_paragraph()  # Add space after feedback
            
            # Add page break before questions
            doc.add_page_break()
                
            # Process questions
            cleaned_text = text
            # Remove summary sections to isolate question blocks
            cleaned_text = re.sub(r"Overall Achievements:.*", "", cleaned_text, flags=re.DOTALL)
            cleaned_text = re.sub(r"Overall Areas of Improvement:.*", "", cleaned_text, flags=re.DOTALL)
            cleaned_text = re.sub(r"Student Total Marks:.*", "", cleaned_text, flags=re.DOTALL)
            cleaned_text = re.sub(r"Total Marks:.*", "", cleaned_text, flags=re.DOTALL)
            cleaned_text = re.sub(r"TeacherFocusedTopics:.*", "", cleaned_text, flags=re.DOTALL)
            cleaned_text = re.sub(r"input tokens:.*", "", cleaned_text, flags=re.DOTALL)
            cleaned_text = re.sub(r"output tokens:.*", "", cleaned_text, flags=re.DOTALL)
            
            # Split into questions
            question_blocks = re.split(r'Question\s+\d+:', cleaned_text)[1:]  # Skip first empty item
            
            for i, q_block in enumerate(question_blocks, 1):
                # Add page break before each question (except first)
                if i > 1:
                    doc.add_page_break()
                
                # Add question header with colored background
                heading = doc.add_heading(level=2)
                run = heading.add_run(f"Question {i}")
                run.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)  # White text
                heading.paragraph_format.space_after = Pt(12)
                
                # Add gray background to heading
                pPr = heading._p.get_or_add_pPr()
                shd = OxmlElement('w:shd')
                shd.set(qn('w:fill'), '4B6B9F')  # Dark blue background
                pPr.append(shd)
                
                # Parse question block
                steps, feedback, score_str, score_explanation, original_question, student_answer, ai_answer, total_marks = self.parse_gpt_output_per_question(q_block)
                
                # Add question content in a bordered box
                if original_question:
                    p = doc.add_paragraph()
                    p.paragraph_format.space_after = Pt(12)
                    p.paragraph_format.left_indent = Inches(0.2)
                    run = p.add_run("📝 Question:\n")
                    run.bold = True
                    run.font.color.rgb = RGBColor(0, 51, 102)  # Dark blue
                    p.add_run(original_question)
                
                # Add student's answer in a different style
                if student_answer:
                    p = doc.add_paragraph()
                    p.paragraph_format.space_after = Pt(12)
                    p.paragraph_format.left_indent = Inches(0.2)
                    run = p.add_run("✏️ Student's Answer:\n")
                    run.bold = True
                    run.font.color.rgb = RGBColor(0, 77, 0)  # Dark green
                    
                    # Add student's answer in a light gray box
                    p = doc.add_paragraph(style='Intense Quote')
                    p.paragraph_format.left_indent = Inches(0.4)
                    p.paragraph_format.right_indent = Inches(0.4)
                    p.paragraph_format.space_before = Pt(6)
                    p.paragraph_format.space_after = Pt(6)
                    p.paragraph_format.shading.background_pattern_color = 'F2F2F2'  # Light gray
                    p.add_run(student_answer)
                
                # Add AI's answer for comparison
                if ai_answer:
                    p = doc.add_paragraph()
                    p.paragraph_format.space_after = Pt(12)
                    p.paragraph_format.left_indent = Inches(0.2)
                    run = p.add_run("🤖 Expected Answer:\n")
                    run.bold = True
                    run.font.color.rgb = RGBColor(102, 0, 102)  # Purple
                    
                    # Add AI's answer in a light purple box
                    p = doc.add_paragraph(style='Intense Quote')
                    p.paragraph_format.left_indent = Inches(0.4)
                    p.paragraph_format.right_indent = Inches(0.4)
                    p.paragraph_format.space_before = Pt(6)
                    p.paragraph_format.space_after = Pt(6)
                    p.paragraph_format.shading.background_pattern_color = 'F5E6FF'  # Light purple
                    p.add_run(ai_answer)
                
                # Add evaluation and score in a bordered box
                if feedback or score_str or score_explanation:
                    p = doc.add_paragraph()
                    p.paragraph_format.space_after = Pt(12)
                    p.paragraph_format.left_indent = Inches(0.2)
                    run = p.add_run("📊 Evaluation")
                    run.bold = True
                    run.font.color.rgb = RGBColor(153, 0, 0)  # Dark red
                    
                    # Add score if available
                    if score_str:
                        p = doc.add_paragraph()
                        p.paragraph_format.left_indent = Inches(0.4)
                        run = p.add_run("Score: ")
                        run.bold = True
                        p.add_run(score_str)
                    
                    # Add feedback if available
                    if feedback:
                        p = doc.add_paragraph()
                        p.paragraph_format.left_indent = Inches(0.4)
                        run = p.add_run("Feedback: ")
                        run.bold = True
                        p.add_run(feedback)
                    
                    # Add explanation if available
                    if score_explanation:
                        p = doc.add_paragraph()
                        p.paragraph_format.left_indent = Inches(0.4)
                        run = p.add_run("Explanation: ")
                        run.bold = True
                        p.add_run(score_explanation)
                    
                    # Add a horizontal line after each question
                    p = doc.add_paragraph()
                    p.paragraph_format.space_before = Pt(12)
                    p.paragraph_format.space_after = Pt(12)
                    p.add_run().add_break()
                    p.runs[0].add_tab()
                    p.runs[0].add_tab()
                    p.add_run("-" * 40).bold = True
            
            # Create directory if it doesn't exist
            report_dir = os.path.join(settings.MEDIA_ROOT, 'evaluation_reports')
            os.makedirs(report_dir, exist_ok=True)
            
            # Generate filename with timestamp
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"evaluation_report_{timestamp}.docx"
            filepath = os.path.join(report_dir, filename)
            
            try:
                # Save the document
                doc.save(filepath)
                
                logger.info(f"DOCX report successfully saved to: {filepath}")
                
                # Return the relative path from MEDIA_ROOT
                relative_path = os.path.relpath(filepath, settings.MEDIA_ROOT)
                return relative_path
                
            except Exception as e:
                logger.error(f"Error saving DOCX report: {str(e)}")
                logger.exception("Full traceback:")
                raise
            
        except Exception as e:
            logger.error(f"Error generating DOCX report: {str(e)}")
            raise

    def _generate_evaluation_report_content(self, text, original_question_file_info, original_answer_file_info, academic_year, selected_class, selected_section, selected_exam, selected_subject):
        logger.info("Generating evaluation report content (LaTeX format) based on sample document.")
        
        report_content_lines = []
        student_overall_score_for_report = 0.0
        overall_areas_of_improvement = ""
        overall_achievements = ""
        parsed_questions_with_marks = []

        # LaTeX Document Preamble
        report_content_lines.append(r"\documentclass{article}")
        report_content_lines.append(r"\usepackage{amsmath, amsfonts, amssymb}")
        report_content_lines.append(r"\usepackage{xurl}") # For breaking long URLs if needed, good for file paths
        report_content_lines.append(r"\usepackage[utf8]{inputenc}")
        report_content_lines.append(r"\usepackage[margin=1in]{geometry}")
        report_content_lines.append(r"\begin{document}")

        # Quiz Evaluation Report - Main Title and Metadata (image_f31e44.png)
        report_content_lines.append(r"\section*{Quiz Evaluation Report}")
        report_content_lines.append(r"\hrule") # Horizontal line as in the sample
        report_content_lines.append(r"\vspace{0.2cm}") # Small space after line

        report_content_lines.append(f"Academic Year: {self._escape_latex_special_chars(academic_year)}\\\\")
        report_content_lines.append(f"Class: {self._escape_latex_special_chars(selected_class)}\\\\")
        report_content_lines.append(f"Section: {self._escape_latex_special_chars(selected_section)}\\\\")
        report_content_lines.append(f"Examination: {self._escape_latex_special_chars(selected_exam)}\\\\")
        report_content_lines.append(f"Subject: {self._escape_latex_special_chars(selected_subject)}\\\\")
        report_content_lines.append(f"Date: {self._escape_latex_special_chars(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))}\\\\")
        report_content_lines.append(r"\vspace{1cm}")

        # Answer Evaluation Report Section (image_f31e62.png)
        report_content_lines.append(r"\section*{Answer Evaluation Report}")
        logger.debug("Initial report header and metadata added to content string.")

        try:
            # Extract overall summaries and marks first
            overall_areas_of_improvement, overall_achievements = self.extract_overall_summary(text)
            logger.debug("Overall summary extracted from AI analysis.")

            student_total_marks_pattern = r"Student Total Marks:\s*([0-9.]+)\s*/\s*([0-9.]+)"
            total_marks_pattern = r"Total Marks:\s*([0-9.]+)"
            input_tokens_pattern = r"input tokens:\s*([0-9.]+)"
            output_tokens_pattern = r"output tokens:\s*([0-9.]+)"

            student_total_match = re.search(student_total_marks_pattern, text)
            overall_total_match = re.search(total_marks_pattern, text)
            input_tokens_match = re.search(input_tokens_pattern, text)
            output_tokens_match = re.search(output_tokens_pattern, text)


            extracted_student_score = 0.0
            extracted_max_score = 0.0
            extracted_total_marks = 0.0 # From "Total Marks: X"
            extracted_input_tokens = 0
            extracted_output_tokens = 0


            if student_total_match:
                try:
                    extracted_student_score = float(student_total_match.group(1).strip())
                    extracted_max_score = float(student_total_match.group(2).strip())
                    logger.debug(f"Extracted Student Total Marks: {extracted_student_score}, Overall Total Marks: {extracted_max_score}")
                except ValueError:
                    logger.warning("Could not parse student or overall total marks from AI. Defaulting to 0.")
            elif overall_total_match: # Fallback if only 'Total Marks' is present, assume it's max score
                try:
                    extracted_max_score = float(overall_total_match.group(1).strip())
                    logger.debug(f"Extracted Overall Total Marks (fallback): {extracted_max_score}")
                except ValueError:
                    logger.warning("Could not parse Total Marks from AI output. Defaulting to 0.")
            
            # Extract Total Marks (if different from overall max from student_total_marks)
            if overall_total_match:
                try:
                    extracted_total_marks = float(overall_total_match.group(1).strip())
                except ValueError:
                    logger.warning("Could not parse 'Total Marks' (separate field). Defaulting to 0.")

            if input_tokens_match:
                try:
                    extracted_input_tokens = int(input_tokens_match.group(1).strip())
                except ValueError:
                    logger.warning("Could not parse input tokens. Defaulting to 0.")
            if output_tokens_match:
                try:
                    extracted_output_tokens = int(output_tokens_match.group(1).strip())
                except ValueError:
                    logger.warning("Could not parse output tokens. Defaulting to 0.")
                                            
            student_overall_score_for_report = extracted_student_score 

            cleaned_text_for_questions = text
            # Remove overall summary sections to isolate question blocks
            cleaned_text_for_questions = re.sub(r"Overall Achievements:.*", "", cleaned_text_for_questions, flags=re.DOTALL)
            cleaned_text_for_questions = re.sub(r"Overall Areas of Improvement:.*", "", cleaned_text_for_questions, flags=re.DOTALL)
            cleaned_text_for_questions = re.sub(r"Student Total Marks:.*", "", cleaned_text_for_questions, flags=re.DOTALL)
            cleaned_text_for_questions = re.sub(r"Total Marks:.*", "", cleaned_text_for_questions, flags=re.DOTALL)
            cleaned_text_for_questions = re.sub(r"TeacherFocusedTopics:.*", "", cleaned_text_for_questions, flags=re.DOTALL)
            cleaned_text_for_questions = re.sub(r"input tokens:.*", "", cleaned_text_for_questions, flags=re.DOTALL)
            cleaned_text_for_questions = re.sub(r"output tokens:.*", "", cleaned_text_for_questions, flags=re.DOTALL)


            parsed_question_blocks = []
            # Updated regex to match "Question N:" or "Question N[a-zA-Z]:"
            first_question_match = re.search(r"Question\s+\d+[a-zA-Z]*:", cleaned_text_for_questions)
            
            if first_question_match:
                content_after_preamble = cleaned_text_for_questions[first_question_match.start():]
                
                # Split by 'Question N:' or 'Question N[a-zA-Z]:' to get individual question blocks
                matches = list(re.finditer(r"(Question\s+\d+[a-zA-Z]*:)", content_after_preamble))
                
                for i, match in enumerate(matches):
                    question_header = match.group(0)
                    start_index = match.end()
                    
                    if i + 1 < len(matches):
                        end_index = matches[i+1].start()
                    else:
                        end_index = len(content_after_preamble)
                    
                    question_body = content_after_preamble[start_index:end_index].strip()
                    parsed_question_blocks.append(question_header + "\n" + question_body)
            else:
                logger.warning("No question blocks found in the text after cleaning.")

            logger.debug(f"Parsed question content blocks count: {len(parsed_question_blocks)}")

        except Exception as e:
            logger.exception(f"Error splitting GPT response or extracting overall summary/total marks: {e}")
            raise

        # Process each question block
        for idx, q_block in enumerate(parsed_question_blocks, 1):
            try:
                logger.info(f"Processing Question {idx}")
                report_content_lines.append(r"\newpage") # New page for each question
                report_content_lines.append(f"\\subsection*{{Question {idx}}}") # Corresponds to "Question 1" in sample

                # Call parse_gpt_output_per_question to get all details, including question_total_marks
                steps, feedback, score_str, score_explanation, original_question_content, student_answer_text, ai_answer_text, question_total_marks_for_db = self.parse_gpt_output_per_question(q_block)

                student_obtained_marks_for_question = 0.0

                if score_str:
                    try:
                        score_parts = score_str.split('/')
                        if len(score_parts) == 2:
                            student_obtained_marks_for_question = float(score_parts[0].strip())
                        elif len(score_parts) == 1: # If score is just "X" without "/Y"
                            student_obtained_marks_for_question = float(score_parts[0].strip())
                    except ValueError:
                        logger.warning(f"Could not parse student obtained score '{score_str}' for question {idx}. Setting student obtained marks to 0.")
                        student_obtained_marks_for_question = 0.0


                if original_question_content and question_total_marks_for_db is not None and student_answer_text is not None and ai_answer_text is not None:
                    parsed_questions_with_marks.append({
                        "question_text": original_question_content, # Clean question content without [X Marks]
                        "marks": question_total_marks_for_db, # Total marks for this question (from each_question_marks)
                        "teachers_marks": student_obtained_marks_for_question, # Student's score
                        "student_answer": student_answer_text,
                        "ai_answer": ai_answer_text,
                        "question_marks": student_obtained_marks_for_question # Redundant with teachers_marks, confirm desired usage
                    })
                    logger.debug(f"Question {idx} data prepared for DB insertion.")
                else:
                    logger.warning(f"Skipping question {idx} for DB insertion due to missing required data: "
                                           f"question_text={bool(original_question_content)}, marks={bool(question_total_marks_for_db is not None)}, "
                                           f"student_answer={bool(student_answer_text)}, ai_answer={bool(ai_answer_text)}")

                # Add Original Question (image_f31e9f.png, image_f31eda.png)
                if original_question_content:
                    report_content_lines.append(r"\subsubsection*{Original Question}")
                    report_content_lines.append(self._escape_latex_special_chars(original_question_content))
                    report_content_lines.append(r"\vspace{0.2cm}") 

                # Add Student's Answer (image_f31e9f.png, image_f31eda.png)
                if student_answer_text:
                    report_content_lines.append(r"\subsubsection*{Student's Answer}")
                    report_content_lines.append(self._escape_latex_special_chars(student_answer_text))
                    report_content_lines.append(r"\vspace{0.2cm}")

                # Add Correct Answer/Solution (image_f31efa.png, image_f31ebd.png)
                if ai_answer_text:
                    report_content_lines.append(r"\subsubsection*{Correct Answer/Solution}")
                    report_content_lines.append(self._escape_latex_special_chars(ai_answer_text))
                    report_content_lines.append(r"\vspace{0.2cm}")

                # Add Score (image_f31efa.png, image_f31ebd.png)
                if score_str:
                    report_content_lines.append(r"\subsubsection*{Score}")
                    report_content_lines.append(self._escape_latex_special_chars(score_str))
                    report_content_lines.append(r"\vspace{0.2cm}")

                # Add Score Explanation (image_f31efa.png, image_f31ebd.png)
                if score_explanation:
                    report_content_lines.append(r"\subsubsection*{Score Explanation}")
                    report_content_lines.append(self._escape_latex_special_chars(score_explanation))
                    report_content_lines.append(r"\vspace{0.2cm}")

                # Add Feedback (image_f31efa.png, image_f31ebd.png)
                if feedback:
                    report_content_lines.append(r"\subsubsection*{Feedback}")
                    report_content_lines.append(self._escape_latex_special_chars(feedback))
                    report_content_lines.append(r"\vspace{0.5cm}") # More vertical space after feedback
                
            except Exception as e:
                logger.exception(f"Error processing Question {idx} for report content generation: {e}")
                report_content_lines.append(f"\\textbf{{Error generating content for Question {idx}:}} {self._escape_latex_special_chars(str(e))}\\\\")
                continue

        # --- Section for Original User Answer Sheet (Scanned/Uploaded) ---
        report_content_lines.append(r"\newpage")
        report_content_lines.append(r"\section*{Original User Answer Sheet (Uploaded File)}")
        report_content_lines.append(r"\hrule")
        report_content_lines.append(r"\vspace{0.2cm}") 

        # Describe the original file type based on original_answer_file_info
        ans_file_type = original_answer_file_info.get('type', 'unknown')
        if ans_file_type in ["jpg", "jpeg", "png"]:
            report_content_lines.append(f"Original answer sheet was provided as an image file (e.g., .{ans_file_type}).\\\\")
        elif ans_file_type == "pdf":
            report_content_lines.append("Original answer sheet was provided as a PDF file.\\\\")
        elif ans_file_type == "docx":
            report_content_lines.append(r"Original DOCX Content (Answer Sheet):\\")
            # If docx content was extracted, include it.
            if original_answer_file_info.get('content'):
                report_content_lines.append(self._escape_latex_special_chars(original_answer_file_info['content']))
            else:
                report_content_lines.append("Text content from original DOCX answer sheet could not be extracted.\\\\")
        else:
            report_content_lines.append("Original answer sheet content not available or not displayable in text format.\\\\")
        report_content_lines.append(r"\vspace{0.5cm}")

        # --- Section for Original Question Paper (Uploaded/Linked) ---
        report_content_lines.append(r"\newpage")
        report_content_lines.append(r"\section*{Original Question Paper (Uploaded/Linked File)}")
        report_content_lines.append(r"\hrule")
        report_content_lines.append(r"\vspace{0.2cm}") 

        # Describe the original file type based on original_question_file_info
        q_file_type = original_question_file_info.get('type', 'unknown')
        if q_file_type in ["jpg", "jpeg", "png"]:
            report_content_lines.append(f"Original question paper was provided as an image file (e.g., .{q_file_type}).\\\\")
        elif q_file_type == "pdf":
            report_content_lines.append("Original question paper was provided as a PDF file.\\\\")
        elif q_file_type == "docx":
            report_content_lines.append(r"Original DOCX Content (Question Paper):\\")
            # If docx content was extracted, include it.
            if original_question_file_info.get('content'):
                report_content_lines.append(self._escape_latex_special_chars(original_question_file_info['content']))
            else:
                report_content_lines.append("Text content from original DOCX question paper could not be extracted.\\\\")
        else:
            report_content_lines.append("Original question paper content not available or not displayable in text format.\\\\")
        report_content_lines.append(r"\vspace{0.5cm}")


        # Overall Summary (image_f321e5.png)
        report_content_lines.append(r"\newpage")
        report_content_lines.append(r"\section*{Overall Summary}")
        report_content_lines.append(r"\hrule")
        report_content_lines.append(r"\vspace{0.2cm}") 

        if overall_areas_of_improvement:
            report_content_lines.append(r"\subsection*{Areas of Improvement:}")
            report_content_lines.append(self._escape_latex_special_chars(overall_areas_of_improvement))
            logger.debug("Overall areas of improvement added to report content.")
        else:
            report_content_lines.append("No specific areas of improvement identified.\\\\")
            logger.debug("No specific areas of improvement identified.")

        if overall_achievements:
            report_content_lines.append(r"\subsection*{Achievements:}")
            report_content_lines.append(self._escape_latex_special_chars(overall_achievements))
            logger.debug("Overall achievements added to report content.")
        else:
            report_content_lines.append("No specific achievements noted.\\\\")
            logger.debug("No specific achievements noted.")

        # Add Marks and Token Info
        report_content_lines.append(r"\vspace{0.5cm}")
        if extracted_student_score is not None and extracted_max_score is not None:
            report_content_lines.append(f"Student Total Marks: {extracted_student_score}/{extracted_max_score}\\\\")
        if extracted_total_marks: # Use this if it's explicitly a "Total Marks" field
            report_content_lines.append(f"Total Marks: {extracted_total_marks}\\\\")
        if extracted_input_tokens:
            report_content_lines.append(f"input tokens: {extracted_input_tokens}\\\\")
        if extracted_output_tokens:
            report_content_lines.append(f"output tokens: {extracted_output_tokens}\\\\")
        
        report_content_lines.append(r"\end{document}")
        
        full_latex_content = "\n".join(report_content_lines)
        logger.info("Full LaTeX report content generated.")

        return full_latex_content, student_overall_score_for_report, overall_areas_of_improvement, overall_achievements, parsed_questions_with_marks

    def _escape_latex_special_chars(self, text):
        """Escapes LaTeX special characters in a given string, preserving math environments."""
        if not isinstance(text, str):
            return ""

        # First, split the text into parts based on inline ($...$) and display ($$...$$) math environments.
        # This regex captures the math environments as groups.
        parts = re.split(r'(\$\$[\s\S]*?\$\$|\$[\s\S]*?\$)', text)
        
        escaped_parts = []
        for i, part in enumerate(parts):
            if i % 2 == 1: # This is a math environment (captured by the regex)
                # Math content inside $...$ or $$...$$ should not be escaped further
                escaped_parts.append(part)
            else: # This is regular text outside of math environments
                # Escape common LaTeX special characters
                part = part.replace("\\", r"\textbackslash{}")
                part = part.replace("&", r"\&")
                part = part.replace("%", r"\%")
                # $ is handled by splitting, but if it appears outside a math block and needs escaping
                # it's better to ensure the regex catches all math.
                # For now, rely on the split for $, and only escape for cases not inside math.
                part = part.replace("#", r"\#")
                part = part.replace("_", r"\_")
                part = part.replace("{", r"\{")
                part = part.replace("}", r"\}")
                part = part.replace("~", r"\textasciitilde{}")
                part = part.replace("^", r"\textasciicircum{}")
                part = part.replace("<", r"\textless{}") # Common in URLs or code
                part = part.replace(">", r"\textgreater{}") # Common in URLs or code
                part = part.replace("|", r"\textbar{}") # Common in code/paths
                escaped_parts.append(part)
        
        return "".join(escaped_parts)


    def parse_gpt_output_per_question(self, text):
        logger.debug("Parsing GPT output per question.")
        steps = [] # Not directly used for LaTeX output, but kept for consistency
        feedback = ""
        score = ""
        score_explanation = ""
        original_question_content = ""
        student_answer_text = ""
        ai_answer_text = "" # This will contain the 'Correct answer' text, potentially with steps.
        question_total_marks_from_text = 0

        next_per_question_section_headers_pattern = r"(?:Student's Answer:|Correct answer:|Score:|Score Explanation:|Feedback:|each_question_marks :)"
        global_or_next_question_terminators = r"(?:Question\s+\d+[a-zA-Z]*:|Student Total Marks:|Total Marks:|Overall Achievements:|Overall Areas of Improvement:|input tokens:|output tokens:|$)"
        any_section_terminator_pattern = next_per_question_section_headers_pattern + r"|" + global_or_next_question_terminators

        # Extract Original Question
        original_question_match = re.search(r"Original Question:(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if original_question_match:
            original_question_content = original_question_match.group(1).strip()
            logger.debug("Original question content extracted.")
            
        # Extract each_question_marks
        each_question_marks_match = re.search(r"each_question_marks\s*:\s*([0-9.]+)", text)
        if each_question_marks_match:
            try:
                question_total_marks_from_text = float(each_question_marks_match.group(1).strip())
                logger.debug(f"Extracted each_question_marks : {question_total_marks_from_text}")
            except ValueError:
                logger.warning("Could not parse each_question_marks. Defaulting to 0.")
                question_total_marks_from_text = 0

        # Extract Student Answer
        student_answer_match = re.search(r"Student Answer:\s*(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if student_answer_match:
            student_answer_text = student_answer_match.group(1).strip()
            logger.debug("Student's answer extracted.")
        elif re.search(r"Student's Answer:\s*(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL):
            student_answer_match = re.search(r"Student's Answer:\s*(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
            if student_answer_match:
                student_answer_text = student_answer_match.group(1).strip()
                logger.debug("Student's answer (fallback) extracted.")

        # Extract Correct answer / AI Solution
        solution_match = re.search(r"Correct answer:\s*(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if solution_match:
            ai_answer_text = solution_match.group(1).strip()
            logger.debug("Correct answer extracted.")
            # Note: 'steps' are now considered part of ai_answer_text string for direct LaTeX inclusion.

        # Extract Score
        score_match = re.search(r"Score:\s*([0-9.]+)(?:\s*/\s*[0-9.]+)?(?:\\s*points)?", text)
        if score_match:
            score = score_match.group(0).replace('points', '').strip() # Capture the full score string like "1/10"
            logger.debug(f"Score extracted: {score}")
            
        # Extract Score Explanation
        score_explanation_match = re.search(r"Score Explanation:(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if score_explanation_match:
            score_explanation = score_explanation_match.group(1).strip()
            logger.debug("Score explanation extracted.")
        elif 'Score Explanation:' in text:
            se_idx = text.find('Score Explanation:')
            if se_idx != -1:
                end_indices_for_se = [m.start() for m in re.finditer(any_section_terminator_pattern, text[se_idx:])]
                end_idx_se_content = min(potential_ends) + se_idx if (potential_ends := [idx for idx in end_indices_for_se if idx != -1]) else len(text)
                score_explanation = text[se_idx + len('Score Explanation:'):end_idx_se_content].strip()
                logger.debug("Score explanation (fallback) extracted.")

        # Extract Feedback
        feedback_match = re.search(r"Feedback:(.*?)(?:" + any_section_terminator_pattern + r")", text, re.DOTALL)
        if feedback_match:
            feedback = feedback_match.group(1).strip()
            logger.debug("Feedback extracted.")
        elif 'Feedback:' in text:
            fb_idx = text.find('Feedback:')
            if fb_idx != -1:
                end_indices_for_fb = [m.start() for m in re.finditer(any_section_terminator_pattern, text[fb_idx:])]
                end_idx_fb_content = min(potential_ends) + fb_idx if (potential_ends := [idx for idx in end_indices_for_fb if idx != -1]) else len(text)
                feedback = text[fb_idx + len('Feedback:'):end_idx_fb_content].strip()
                logger.debug("Feedback (fallback) extracted.")

        logger.debug(f'score_explanation:\n{score_explanation}')
        logger.debug(f'feedback:\n{feedback}')

        return steps, feedback, score, score_explanation, original_question_content, student_answer_text, ai_answer_text, question_total_marks_from_text

    def extract_overall_summary(self, full_gpt_text):
        logger.debug("Extracting overall summary.")
        areas_of_improvement = ""
        achievements = ""

        # Using non-greedy and explicit delimiters for robust extraction
        # Also handling potential variations in "Achievements" spelling if any.
        achievements_pattern = r"(?:Overall\s+Achievements|Achievments):\s*(.*?)(?=(?:Overall\s+Areas\s+of\s+Improvement|Areas\s+of\s+Improvement|Question\s+\d+|Student Total Marks:|Total Marks:|TeacherFocusedTopics:|input tokens:|output tokens:|$))"
        aoi_pattern = r"(?:Overall\s+Areas\s+of\s+Improvement|Areas\s+of\s+Improvement):\s*(.*?)(?=(?:Overall\s+Achievements|Achievments|Question\s+\d+|Student Total Marks:|Total Marks:|TeacherFocusedTopics:|input tokens:|output tokens:|$))"

        # Try to find both, then clean up based on what's found
        achievements_match = re.search(achievements_pattern, full_gpt_text, re.DOTALL | re.IGNORECASE)
        if achievements_match:
            achievements = achievements_match.group(1).strip()
            # Remove achievements from text before searching for AOI to avoid overlap
            temp_text_for_aoi = full_gpt_text[:achievements_match.start()] + full_gpt_text[achievements_match.end():]
            logger.debug("Achievements extracted.")
        else:
            temp_text_for_aoi = full_gpt_text
            logger.debug("No achievements found.")

        aoi_match = re.search(aoi_pattern, temp_text_for_aoi, re.DOTALL | re.IGNORECASE)
        if aoi_match:
            areas_of_improvement = aoi_match.group(1).strip()
            logger.debug("Areas of improvement extracted.")
        else:
            logger.debug("No areas of improvement found.")

        return areas_of_improvement, achievements

    # Removed render_math_content as requested, ensuring no calls to it exist.
    # The _generate_evaluation_report_content will now put LaTeX content directly.