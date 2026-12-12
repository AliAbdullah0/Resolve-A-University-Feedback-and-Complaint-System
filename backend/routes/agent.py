from fastapi import APIRouter, Depends, HTTPException
from database import get_prisma
from routes.auth import get_current_user
from auth import check_role
import google.generativeai as genai
import os

router = APIRouter()

# Initialize Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-pro')
else:
    model = None


async def get_complaint_context() -> str:
    """Fetch recent complaint data to provide context to the AI."""
    prisma = get_prisma()
    
    # Get recent complaints
    recent_complaints = await prisma.complaint.find_many(
        take=20,
        order={"created_at": "desc"},
        include={"department": True, "category": True}
    )
    
    # Get statistics
    all_complaints = await prisma.complaint.find_many()
    total = len(all_complaints)
    resolved = len([c for c in all_complaints if c.status == "Resolved"])
    pending = len([c for c in all_complaints if c.status in ["Submitted", "Under Review", "In Progress"]])
    
    context = f"""
Recent Complaints Summary:
- Total complaints: {total}
- Resolved: {resolved}
- Pending: {pending}

Recent Complaints:
"""
    
    for comp in recent_complaints[:10]:
        dept_name = comp.department.name if comp.department else "Unassigned"
        cat_name = comp.category.name if comp.category else "Uncategorized"
        context += f"\n- {comp.reference_number}: {comp.subject} (Status: {comp.status}, Department: {dept_name}, Category: {cat_name})"
    
    return context


@router.post("/chat")
async def chat(message: dict, current_user = Depends(get_current_user)):
    """Chat with AI agent about complaints and feedback."""
    if not check_role(current_user.role, ["staff", "admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    if not model:
        raise HTTPException(status_code=503, detail="AI service not available. Please configure GEMINI_API_KEY.")
    
    user_message = message.get("message", "").strip()
    if not user_message:
        raise HTTPException(status_code=400, detail="Message is required")
    
    try:
        # Get complaint context
        complaint_context = await get_complaint_context()
        
        # Create system prompt
        system_prompt = f"""
You are a helpful AI assistant for a University Feedback System called "Resolve". 
You help staff and administrators answer questions about complaints, suggestions, and feedback.

Current system context:
{complaint_context}

Your role:
- Answer questions about complaints, their status, and patterns
- Help analyze complaint trends and suggest improvements
- Provide insights on feedback and suggestions
- Be professional, helpful, and concise
- If you don't know something, say so honestly
- Always base your answers on the provided context when available

Guidelines:
- Keep responses concise (2-3 sentences when possible)
- Be factual and reference specific complaints when helpful
- Suggest actionable insights when appropriate
- Maintain a professional and helpful tone
"""
        
        # Combine system prompt with user message
        full_prompt = f"{system_prompt}\n\nUser: {user_message}\n\nAssistant:"
        
        # Generate response
        response = model.generate_content(full_prompt)
        response_text = response.text.strip()
        
        return {"response": response_text}
    
    except Exception as e:
        print(f"Error in agent chat: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate response")
