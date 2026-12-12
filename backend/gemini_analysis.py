import os
from typing import List, Dict, Optional
from database import get_prisma
import google.generativeai as genai

# Initialize Gemini API
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-pro')
else:
    model = None
    print("Warning: GEMINI_API_KEY not set. AI features will be disabled.")


async def suggest_categories_with_gemini(text: str) -> List[Dict]:
    """Suggest categories using Gemini AI for semantic understanding."""
    if not model:
        from text_analysis import suggest_categories
        return await suggest_categories(text)
    
    prisma = get_prisma()
    categories = await prisma.category.find_many()
    
    if not categories:
        return []
    
    category_list = "\n".join([f"{cat.id}: {cat.name}" for cat in categories])
    
    prompt = f"""
You are a complaint categorization assistant for a university feedback system.

Available categories:
{category_list}

Analyze the following complaint description and suggest the most appropriate category:

Complaint: "{text}"

Return ONLY a JSON array with the top 2 suggested categories in this format:
[
  {{"category_id": 1, "category_name": "Category Name", "confidence": 0.95, "reasoning": "brief explanation"}},
  {{"category_id": 2, "category_name": "Category Name", "confidence": 0.80, "reasoning": "brief explanation"}}
]

The confidence should be a number between 0 and 1.
"""
    
    try:
        response = model.generate_content(prompt)
        response_text = response.text.strip()
        
        import json
        import re
        
        json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
        if json_match:
            response_text = json_match.group(0)
        
        suggestions = json.loads(response_text)
        
        # Validate the response format
        validated = []
        for suggestion in suggestions:
            if 'category_id' in suggestion and 'category_name' in suggestion:
                validated.append({
                    'category_id': suggestion['category_id'],
                    'category_name': suggestion['category_name'],
                    'confidence': suggestion.get('confidence', 0.5),
                    'reasoning': suggestion.get('reasoning', '')
                })
        
        return validated[:2]
    
    except Exception as e:
        print(f"Error in Gemini category suggestion: {e}")
        # Fallback to keyword-based matching
        from text_analysis import suggest_categories
        return await suggest_categories(text)


async def find_similar_with_gemini(complaint_id: int, threshold: float = 0.3, limit: int = 5) -> List[Dict]:
    """Find similar complaints using Gemini AI for semantic similarity."""
    if not model:
        # Fallback to Jaccard similarity if API key not set
        from text_analysis import find_similar
        return await find_similar(complaint_id, threshold)
    
    prisma = get_prisma()
    target = await prisma.complaint.find_unique(where={"id": complaint_id})
    
    if not target:
        return []
    
    complaints = await prisma.complaint.find_many(
        where={"id": {"not": complaint_id}},
        take=50,
        order={"created_at": "desc"}
    )
    
    if not complaints:
        return []
    
    target_desc = target.description
    target_subject = target.subject
    
    complaints_list = "\n".join([
        f"ID: {comp.id}, Ref: {comp.reference_number}, Subject: {comp.subject}, Description: {comp.description}"
        for comp in complaints
    ])
    
    prompt = f"""
You are a complaint similarity analyzer for a university feedback system.

Target complaint:
Subject: "{target_subject}"
Description: "{target_desc}"

Here are other complaints to compare:
{complaints_list}

Analyze and find the most similar complaints based on semantic meaning, not just keyword matching.

Return ONLY a JSON array with the top {limit} similar complaints in this format:
[
  {{"complaint_id": 1, "reference_number": "CMP-2026-00123", "subject": "Subject", "similarity_score": 0.85, "reasoning": "brief explanation of similarity"}},
  {{"complaint_id": 2, "reference_number": "CMP-2026-00124", "subject": "Subject", "similarity_score": 0.75, "reasoning": "brief explanation"}}
]

The similarity_score should be a number between 0 and 1.
Only include complaints with similarity_score >= {threshold}.
"""
    
    try:
        response = model.generate_content(prompt)
        response_text = response.text.strip()
        
        # Extract JSON from response
        import json
        import re
        
        json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
        if json_match:
            response_text = json_match.group(0)
        
        similar = json.loads(response_text)
        
        # Validate and format response
        validated = []
        for item in similar:
            if 'complaint_id' in item and 'reference_number' in item:
                validated.append({
                    'complaint_id': item['complaint_id'],
                    'reference_number': item['reference_number'],
                    'subject': item['subject'],
                    'score': item.get('similarity_score', 0.5),
                    'reasoning': item.get('reasoning', '')
                })
        
        # Sort by similarity score
        validated.sort(key=lambda x: x['score'], reverse=True)
        return validated
    
    except Exception as e:
        print(f"Error in Gemini similarity search: {e}")
        # Fallback to Jaccard similarity
        from text_analysis import find_similar
        return await find_similar(complaint_id, threshold)


async def extract_key_issues(text: str) -> List[str]:
    """Extract key issues/themes from complaint description using Gemini."""
    if not model:
        # Fallback to simple word extraction
        from text_analysis import clean_text
        words = clean_text(text)
        return list(set(words))[:10]
    
    prompt = f"""
You are a complaint analysis assistant for a university feedback system.

Analyze the following complaint description and extract the key issues or themes mentioned:

Complaint: "{text}"

Return ONLY a JSON array of key issues in this format:
["issue1", "issue2", "issue3"]

Limit to 5-10 key issues.
"""
    
    try:
        response = model.generate_content(prompt)
        response_text = response.text.strip()
        
        import json
        import re
        
        json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
        if json_match:
            response_text = json_match.group(0)
        
        issues = json.loads(response_text)
        return issues if isinstance(issues, list) else []
    
    except Exception as e:
        print(f"Error in Gemini key issues extraction: {e}")
        from text_analysis import clean_text
        words = clean_text(text)
        return list(set(words))[:10]


async def generate_response_suggestion(complaint_description: str, complaint_status: str) -> str:
    """Generate a suggested response for a complaint using Gemini."""
    if not model:
        return None
    
    prompt = f"""
You are a helpful university staff member drafting a response to a student complaint.

Complaint description: "{complaint_description}"
Current status: {complaint_status}

Draft a professional, empathetic response that:
1. Acknowledges the student's concern
2. Explains what action is being taken or will be taken
3. Provides a timeline if appropriate
4. Maintains a helpful and professional tone

Keep the response concise (2-3 sentences maximum).
"""
    
    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        print(f"Error in Gemini response generation: {e}")
        return None
