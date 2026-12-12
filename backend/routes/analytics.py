from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from datetime import datetime, timedelta
import csv
import io
from database import get_prisma, is_overdue
from routes.auth import get_current_user
from auth import check_role
from text_analysis import top_terms, get_top_phrases
from models import ComplaintStats, DepartmentStats, CategoryStats, TopTerm, TimeSeriesData

router = APIRouter()

@router.get("/stats")
async def get_stats(
    department: int = None,
    category: int = None,
    date_from: str = None,
    date_to: str = None,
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
    if date_from:
        where["created_at"] = {"gte": datetime.fromisoformat(date_from)}
    if date_to:
        if "created_at" in where:
            where["created_at"]["lte"] = datetime.fromisoformat(date_to)
        else:
            where["created_at"] = {"lte": datetime.fromisoformat(date_to)}
    
    all_complaints = await prisma.complaint.find_many(where=where)
    
    total = len(all_complaints)
    resolved = len([c for c in all_complaints if c.status == "Resolved"])
    unresolved = len([c for c in all_complaints if c.status not in ["Resolved", "Rejected"]])
    pending = len([c for c in all_complaints if c.status in ["Submitted", "Under Review", "In Progress"]])
    overdue = len([c for c in all_complaints if is_overdue(c)])
    
    return {
        "total": total,
        "resolved": resolved,
        "unresolved": unresolved,
        "pending": pending,
        "overdue": overdue
    }

@router.get("/departments")
async def get_department_stats(
    date_from: str = None,
    date_to: str = None,
    current_user = Depends(get_current_user)
):
    if not check_role(current_user.role, ["staff", "admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    where = {}
    
    if date_from:
        where["created_at"] = {"gte": datetime.fromisoformat(date_from)}
    if date_to:
        if "created_at" in where:
            where["created_at"]["lte"] = datetime.fromisoformat(date_to)
        else:
            where["created_at"] = {"lte": datetime.fromisoformat(date_to)}
    
    complaints = await prisma.complaint.find_many(
        where=where,
        include={"department": True}
    )
    
    dept_counts = {}
    for c in complaints:
        if c.department:
            dept_id = c.department.id
            dept_name = c.department.name
            dept_counts[dept_id] = dept_counts.get(dept_id, {"department_id": dept_id, "department_name": dept_name, "count": 0})
            dept_counts[dept_id]["count"] += 1
    
    return {
        "departments": list(dept_counts.values())
    }

@router.get("/categories")
async def get_category_stats(
    date_from: str = None,
    date_to: str = None,
    current_user = Depends(get_current_user)
):
    if not check_role(current_user.role, ["staff", "admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    where = {}
    
    if date_from:
        where["created_at"] = {"gte": datetime.fromisoformat(date_from)}
    if date_to:
        if "created_at" in where:
            where["created_at"]["lte"] = datetime.fromisoformat(date_to)
        else:
            where["created_at"] = {"lte": datetime.fromisoformat(date_to)}
    
    complaints = await prisma.complaint.find_many(
        where=where,
        include={"category": True}
    )
    
    cat_counts = {}
    for c in complaints:
        if c.category:
            cat_id = c.category.id
            cat_name = c.category.name
            cat_counts[cat_id] = cat_counts.get(cat_id, {"category_id": cat_id, "category_name": cat_name, "count": 0})
            cat_counts[cat_id]["count"] += 1
    
    return {
        "categories": list(cat_counts.values())
    }

@router.get("/top-terms")
async def get_top_terms_analytics(
    department: int = None,
    date_from: str = None,
    date_to: str = None,
    n: int = 10,
    current_user = Depends(get_current_user)
):
    if not check_role(current_user.role, ["staff", "admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    where = {}
    
    if department:
        where["department_id"] = department
    if date_from:
        where["created_at"] = {"gte": datetime.fromisoformat(date_from)}
    if date_to:
        if "created_at" in where:
            where["created_at"]["lte"] = datetime.fromisoformat(date_to)
        else:
            where["created_at"] = {"lte": datetime.fromisoformat(date_to)}
    
    complaints = await prisma.complaint.find_many(where=where)
    descriptions = [c.description for c in complaints]
    terms = top_terms(descriptions, n)
    
    return {
        "terms": [
            {"term": t[0], "count": t[1]}
            for t in terms
        ]
    }

@router.get("/top-phrases")
async def get_top_phrases_analytics(
    department: int = None,
    date_from: str = None,
    date_to: str = None,
    n: int = 10,
    current_user = Depends(get_current_user)
):
    if not check_role(current_user.role, ["staff", "admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    where = {}
    
    if department:
        where["department_id"] = department
    if date_from:
        where["created_at"] = {"gte": datetime.fromisoformat(date_from)}
    if date_to:
        if "created_at" in where:
            where["created_at"]["lte"] = datetime.fromisoformat(date_to)
        else:
            where["created_at"] = {"lte": datetime.fromisoformat(date_to)}
    
    complaints = await prisma.complaint.find_many(where=where)
    descriptions = [c.description for c in complaints]
    phrases = get_top_phrases(descriptions, n)
    
    return {
        "phrases": [
            {"phrase": p[0], "count": p[1]}
            for p in phrases
        ]
    }

@router.get("/timeline")
async def get_timeline(
    period: str = "daily",
    date_from: str = None,
    date_to: str = None,
    department: int = None,
    category: int = None,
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
    if date_from:
        where["created_at"] = {"gte": datetime.fromisoformat(date_from)}
    if date_to:
        if "created_at" in where:
            where["created_at"]["lte"] = datetime.fromisoformat(date_to)
        else:
            where["created_at"] = {"lte": datetime.fromisoformat(date_to)}
    
    complaints = await prisma.complaint.find_many(where=where)
    
    timeline_data = {}
    for comp in complaints:
        if period == "daily":
            date_key = comp.created_at.strftime("%Y-%m-%d")
        elif period == "weekly":
            date_key = comp.created_at.strftime("%Y-W%U")
        else:
            date_key = comp.created_at.strftime("%Y-%m")
        
        if date_key not in timeline_data:
            timeline_data[date_key] = {"received": 0, "resolved": 0}
        
        timeline_data[date_key]["received"] += 1
        if comp.status == "Resolved":
            timeline_data[date_key]["resolved"] += 1
    
    sorted_dates = sorted(timeline_data.keys())
    
    return {
        "timeline": [
            {
                "date": date,
                "received": timeline_data[date]["received"],
                "resolved": timeline_data[date]["resolved"]
            }
            for date in sorted_dates
        ]
    }

@router.get("/avg-resolution-time")
async def get_avg_resolution_time(
    department: int = None,
    date_from: str = None,
    date_to: str = None,
    current_user = Depends(get_current_user)
):
    if not check_role(current_user.role, ["staff", "admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    where = {
        "status": "Resolved",
        "resolved_at": {"not": None}
    }
    
    if department:
        where["department_id"] = department
    if date_from:
        where["created_at"] = {"gte": datetime.fromisoformat(date_from)}
    if date_to:
        if "created_at" in where:
            where["created_at"]["lte"] = datetime.fromisoformat(date_to)
        else:
            where["created_at"] = {"lte": datetime.fromisoformat(date_to)}
    
    complaints = await prisma.complaint.find_many(where=where)
    
    if not complaints:
        return {"avg_days": 0}
    
    total_days = sum([(c.resolved_at - c.created_at).days for c in complaints if c.resolved_at and c.created_at])
    avg_days = total_days / len(complaints)
    
    return {"avg_days": round(avg_days, 2)}

@router.get("/export")
async def export_complaints(
    department: int = None,
    category: int = None,
    status: str = None,
    date_from: str = None,
    date_to: str = None,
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
    
    complaints = await prisma.complaint.find_many(where=where)
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    writer.writerow([
        "Reference Number", "Type", "Subject", "Description", "Status",
        "Department ID", "Category ID", "Created At", "Resolved At"
    ])
    
    for comp in complaints:
        writer.writerow([
            comp.reference_number,
            comp.type,
            comp.subject,
            comp.description,
            comp.status,
            comp.department_id,
            comp.category_id,
            comp.created_at.isoformat(),
            comp.resolved_at.isoformat() if comp.resolved_at else ""
        ])
    
    output.seek(0)
    
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode('utf-8')),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=complaints_export.csv"}
    )
