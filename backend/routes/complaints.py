from fastapi import APIRouter, Header, HTTPException, Depends, Query
from datetime import datetime, timedelta
from database import get_prisma, is_overdue
from routes.auth import get_current_user
from auth import check_role
from models import ComplaintCreate, ComplaintUpdate, ComplaintResponse, ResponseCreate, ResponseResponse, StatusHistoryResponse
from text_analysis import suggest_categories, find_similar
from gemini_analysis import suggest_categories_with_gemini, find_similar_with_gemini

router = APIRouter()

async def generate_reference_number():
    prisma = get_prisma()
    year = datetime.now().year
    count = await prisma.complaint.count(
        where={
            "reference_number": {"startswith": f"CMP-{year}-"}
        }
    )
    return f"CMP-{year}-{count + 1:05d}"

async def update_complaint_status(complaint_id: int, new_status: str, user_id: int):
    prisma = get_prisma()
    complaint = await prisma.complaint.find_unique(where={"id": complaint_id})
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    
    old_status = complaint.status
    resolved_at = None
    if new_status == "Resolved":
        resolved_at = datetime.utcnow()
    
    await prisma.complaint.update(
        where={"id": complaint_id},
        data={
            "status": new_status,
            "resolved_at": resolved_at
        }
    )
    
    await prisma.statushistory.create({
        "complaint_id": complaint_id,
        "old_status": old_status,
        "new_status": new_status,
        "changed_by": user_id
    })
    
    return await prisma.complaint.find_unique(where={"id": complaint_id})

@router.post("/submit")
async def submit_complaint(
    data: ComplaintCreate,
    current_user = Depends(get_current_user)
):
    prisma = get_prisma()
    reference_number = await generate_reference_number()
    

    category_suggestions = await suggest_categories_with_gemini(data.description)
    suggested_category_id = category_suggestions[0]['category_id'] if category_suggestions else None
    
    complaint = await prisma.complaint.create({
        "reference_number": reference_number,
        "student_id": current_user.id,
        "department_id": data.department_id,
        "category_id": None,
        "suggested_category_id": suggested_category_id,
        "type": data.type,
        "subject": data.subject,
        "description": data.description,
        "status": "Submitted"
    })
    
    return {
        "reference_number": reference_number,
        "message": "Complaint submitted successfully"
    }

@router.get("/list")
async def list_complaints(
    department: int = None,
    category: int = None,
    status: str = None,
    date_from: str = None,
    date_to: str = None,
    page: int = 1,
    limit: int = 10,
    current_user = Depends(get_current_user)
):
    if not check_role(current_user.role, ["staff", "admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    where = {}
    
    if department:
        where["department_id"] = department
    if category:
        where["category_id"] = category
    if status:
        where["status"] = status
    if date_from:
        where["created_at"] = {"gte": datetime.fromisoformat(date_from)}
    if date_to:
        if "created_at" in where:
            where["created_at"]["lte"] = datetime.fromisoformat(date_to)
        else:
            where["created_at"] = {"lte": datetime.fromisoformat(date_to)}
    
    total = await prisma.complaint.count(where=where)
    skip = (page - 1) * limit
    complaints = await prisma.complaint.find_many(
        where=where,
        skip=skip,
        take=limit,
        order={"created_at": "desc"}
    )
    
    result = []
    for comp in complaints:
        comp_dict = {
            "id": comp.id,
            "reference_number": comp.reference_number,
            "student_id": comp.student_id,
            "department_id": comp.department_id,
            "category_id": comp.category_id,
            "suggested_category_id": comp.suggested_category_id,
            "type": comp.type,
            "subject": comp.subject,
            "description": comp.description,
            "status": comp.status,
            "assigned_staff_id": comp.assigned_staff_id,
            "created_at": comp.created_at,
            "resolved_at": comp.resolved_at,
            "is_overdue": is_overdue(comp)
        }
        result.append(comp_dict)
    
    return {
        "complaints": result,
        "total": total,
        "page": page,
        "limit": limit
    }

@router.get("/my")
async def my_complaints(
    search: str = None,
    current_user = Depends(get_current_user)
):
    prisma = get_prisma()
    
    if current_user.role == "student":
        where = {"student_id": current_user.id}
        if search:
            where["OR"] = [
                {"reference_number": {"contains": search}},
                {"subject": {"contains": search}}
            ]
        complaints = await prisma.complaint.find_many(
            where=where,
            order={"created_at": "desc"}
        )
    else:
        complaints = []
    
    result = []
    for comp in complaints:
        comp_dict = {
            "id": comp.id,
            "reference_number": comp.reference_number,
            "student_id": comp.student_id,
            "department_id": comp.department_id,
            "category_id": comp.category_id,
            "suggested_category_id": comp.suggested_category_id,
            "type": comp.type,
            "subject": comp.subject,
            "description": comp.description,
            "status": comp.status,
            "assigned_staff_id": comp.assigned_staff_id,
            "created_at": comp.created_at,
            "resolved_at": comp.resolved_at,
            "is_overdue": is_overdue(comp)
        }
        result.append(comp_dict)
    
    return {"complaints": result}

@router.get("/{complaint_id}")
async def get_complaint(
    complaint_id: int,
    current_user = Depends(get_current_user)
):
    prisma = get_prisma()
    complaint = await prisma.complaint.find_unique(
        where={"id": complaint_id},
        include={
            "responses": True,
            "status_history": True
        }
    )
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    
    if current_user.role == "student" and complaint.student_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only view your own complaints")
    
    return {
        "complaint": {
            "id": complaint.id,
            "reference_number": complaint.reference_number,
            "student_id": complaint.student_id,
            "department_id": complaint.department_id,
            "category_id": complaint.category_id,
            "suggested_category_id": complaint.suggested_category_id,
            "type": complaint.type,
            "subject": complaint.subject,
            "description": complaint.description,
            "status": complaint.status,
            "assigned_staff_id": complaint.assigned_staff_id,
            "created_at": complaint.created_at,
            "resolved_at": complaint.resolved_at,
            "is_overdue": is_overdue(complaint)
        },
        "responses": [
            {
                "id": r.id,
                "complaint_id": r.complaint_id,
                "staff_id": r.staff_id,
                "message": r.message,
                "created_at": r.created_at
            }
            for r in complaint.responses
        ],
        "status_history": [
            {
                "id": h.id,
                "complaint_id": h.complaint_id,
                "old_status": h.old_status,
                "new_status": h.new_status,
                "changed_by": h.changed_by,
                "changed_at": h.changed_at
            }
            for h in complaint.status_history
        ]
    }

@router.put("/{complaint_id}")
async def update_complaint(
    complaint_id: int,
    data: ComplaintUpdate,
    current_user = Depends(get_current_user)
):
    if not check_role(current_user.role, ["staff", "admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    complaint = await prisma.complaint.find_unique(where={"id": complaint_id})
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    
    update_data = {}
    if data.assigned_staff_id is not None:
        update_data["assigned_staff_id"] = data.assigned_staff_id
    if data.category_id is not None:
        update_data["category_id"] = data.category_id
    
    if update_data:
        await prisma.complaint.update(
            where={"id": complaint_id},
            data=update_data
        )
    
    if data.status and data.status != complaint.status:
        await update_complaint_status(complaint_id, data.status, current_user.id)
    
    return {"message": "Complaint updated successfully"}

@router.post("/{complaint_id}/response")
async def add_response(
    complaint_id: int,
    data: ResponseCreate,
    current_user = Depends(get_current_user)
):
    if not check_role(current_user.role, ["staff", "admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    complaint = await prisma.complaint.find_unique(where={"id": complaint_id})
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    
    await prisma.response.create({
        "complaint_id": complaint_id,
        "staff_id": current_user.id,
        "message": data.message
    })
    
    return {"message": "Response added successfully"}

@router.get("/{complaint_id}/similar")
async def get_similar_complaints(
    complaint_id: int,
    current_user = Depends(get_current_user)
):
    if not check_role(current_user.role, ["staff", "admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    # Use Gemini for similarity search (falls back to Jaccard if API key not set)
    similar = await find_similar_with_gemini(complaint_id)
    
    return {"similar_complaints": similar}
