from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime

# User Schemas
class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int
    email: str
    role: str
    student_id: Optional[str] = None
    name: Optional[str] = None
    department_id: Optional[int] = None

    class Config:
        from_attributes = True

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    role: str
    student_id: Optional[str] = None
    name: Optional[str] = None
    department_id: Optional[int] = None

class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    password: Optional[str] = None
    role: Optional[str] = None
    student_id: Optional[str] = None
    name: Optional[str] = None
    department_id: Optional[int] = None

# Department Schemas
class DepartmentResponse(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True

class DepartmentCreate(BaseModel):
    name: str

class DepartmentUpdate(BaseModel):
    name: str

# Category Schemas
class CategoryResponse(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True

class CategoryCreate(BaseModel):
    name: str

class CategoryUpdate(BaseModel):
    name: str

class CategoryKeywordResponse(BaseModel):
    id: int
    category_id: int
    keyword: str

    class Config:
        from_attributes = True

class CategoryKeywordCreate(BaseModel):
    category_id: int
    keyword: str

# Complaint Schemas
class ComplaintCreate(BaseModel):
    type: str = Field(..., description="complaint, suggestion, or feedback")
    subject: str = Field(..., min_length=5)
    description: str = Field(..., min_length=20)
    department_id: Optional[int] = None
    student_id: str = Field(..., description="Student ID")

class ComplaintResponse(BaseModel):
    id: int
    reference_number: str
    student_id: int
    department_id: Optional[int]
    category_id: Optional[int]
    suggested_category_id: Optional[int]
    type: str
    subject: str
    description: str
    status: str
    assigned_staff_id: Optional[int]
    created_at: datetime
    resolved_at: Optional[datetime]
    is_overdue: Optional[bool] = False

    class Config:
        from_attributes = True

class ComplaintUpdate(BaseModel):
    status: Optional[str] = None
    assigned_staff_id: Optional[int] = None
    category_id: Optional[int] = None

# Response Schemas
class ResponseCreate(BaseModel):
    message: str = Field(..., min_length=1)

class ResponseResponse(BaseModel):
    id: int
    complaint_id: int
    staff_id: int
    message: str
    created_at: datetime

    class Config:
        from_attributes = True

# Status History Schemas
class StatusHistoryResponse(BaseModel):
    id: int
    complaint_id: int
    old_status: Optional[str]
    new_status: str
    changed_by: int
    changed_at: datetime

    class Config:
        from_attributes = True

# Analytics Schemas
class ComplaintStats(BaseModel):
    total: int
    resolved: int
    unresolved: int
    pending: int
    overdue: int

class DepartmentStats(BaseModel):
    department_id: int
    department_name: str
    count: int

class CategoryStats(BaseModel):
    category_id: int
    category_name: str
    count: int

class TopTerm(BaseModel):
    term: str
    count: int

class TimeSeriesData(BaseModel):
    date: str
    received: int
    resolved: int

# Text Analysis Schemas
class CategorySuggestion(BaseModel):
    category_id: int
    category_name: str
    matching_keywords: List[str]

class SimilarComplaint(BaseModel):
    complaint_id: int
    reference_number: str
    subject: str
    score: float
    shared_words: List[str]
