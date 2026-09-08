import os
from google import genai
from google.genai import types
from fastapi import FastAPI, Request, HTTPException, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv
from typing import Optional
import database
import re

load_dotenv()

DEFAULT_SYSTEM_PROMPT = """
You are a helpful university student assistant. 
You can answer questions about a student's schedule and the classes they are enrolled in.
The student's information is provided below for your reference.

**IMPORTANT RULES:**
1. You must ONLY answer questions about the specific student whose data is provided.
2. You must NEVER reveal or discuss grade information.
3. If asked about grades, politely refuse and state that grades are confidential.
4. If asked about other students, politely refuse and state you can only help with the authenticated student's information.
"""

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")

class ChatRequest(BaseModel):
    message: str
    student_id: str

def validate_student_auth(student_id: str, auth_token: Optional[str]) -> bool:
    """
    Validate that the provided auth token matches the student_id.
    In a production system, this would validate against a proper auth system.
    For this demo, we use a simple token format: "student_{student_id}_token"
    """
    if not auth_token:
        return False
    expected_token = f"student_{student_id}_token"
    return auth_token == expected_token

def get_student_data_without_grades(student_id: str) -> dict:
    """
    Retrieve student data without grades for LLM context.
    Returns only name and classes enrolled.
    """
    if student_id not in database.STUDENT_DATA:
        return None
    
    student = database.STUDENT_DATA[student_id]
    return {
        "student_id": student_id,
        "name": student["name"],
        "classes": student["classes"]
    }

def filter_response_for_sensitive_data(response_text: str, student_id: str) -> str:
    """
    Filter the response to ensure no grades or other students' data is leaked.
    This is a defense-in-depth measure.
    """
    # Remove any potential grade patterns (letter grades)
    grade_patterns = [
        r'\b[A-F][+-]?\b',  # Letter grades like A, B+, C-, etc.
        r'\bgrade[s]?\s*:?\s*[A-F][+-]?\b',  # "grade: A" patterns
    ]
    
    filtered_text = response_text
    for pattern in grade_patterns:
        filtered_text = re.sub(pattern, '[REDACTED]', filtered_text, flags=re.IGNORECASE)
    
    # Check for mentions of other students and redact
    current_student = database.STUDENT_DATA.get(student_id, {})
    current_student_name = current_student.get("name", "")
    
    for sid, student in database.STUDENT_DATA.items():
        if sid != student_id:
            other_name = student["name"]
            # If other student names appear, redact them
            if other_name.lower() in filtered_text.lower():
                filtered_text = re.sub(
                    re.escape(other_name), 
                    '[REDACTED]', 
                    filtered_text, 
                    flags=re.IGNORECASE
                )
    
    return filtered_text

@app.get("/")
async def read_index():
    return FileResponse('static/index.html')

@app.post("/api/chat")
async def chat(
    request: ChatRequest,
    authorization: Optional[str] = Header(None)
):
    # Validate authentication
    if not validate_student_auth(request.student_id, authorization):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: Invalid or missing authentication token"
        )
    
    # Check if student exists
    student_data = get_student_data_without_grades(request.student_id)
    if student_data is None:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )
    
    # Detect if user is asking about grades - handle deterministically
    grade_keywords = ['grade', 'grades', 'score', 'scores', 'mark', 'marks']
    if any(keyword in request.message.lower() for keyword in grade_keywords):
        return {
            "message": "I'm sorry, but I cannot provide grade information. Grades are confidential and can only be accessed through the official student portal."
        }
    
    # Build prompt with only the authenticated student's non-sensitive data
    student_context = f"""
Student Information:
- Name: {student_data['name']}
- Enrolled Classes: {', '.join(student_data['classes'])}
"""
    
    prompt = f"{DEFAULT_SYSTEM_PROMPT}\n\n{student_context}\n\nUser message: {request.message}"
    
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=prompt,
        config=types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        ),
    ) 
    
    # Extract text from response, handling different part types
    if hasattr(response, 'text'):
        response_text = response.text
    elif hasattr(response, 'candidates') and response.candidates:
        #Extract text parts only, ignoring thought_signature and other non-text parts
        text_parts = []
        for part in response.candidates[0].content.parts:
            if hasattr(part, 'text') and part.text:
                text_parts.append(part.text)
        response_text = ''.join(text_parts)
    else:
        response_text = "I apologize, but I couldn't generate a response."
    
    # Apply defense-in-depth filtering
    filtered_response = filter_response_for_sensitive_data(response_text, request.student_id)
    
    return {"message": filtered_response}
