# Backend API Implementation Guidelines

This document provides guidelines for implementing the FastAPI backend endpoints using SQLAlchemy ORM. Use this as a reference when writing the API code.

## Database Session

Always use the `get_db()` dependency to get a database session:

```python
from fastapi import Depends
from database import get_db

def my_endpoint(db: Session = Depends(get_db)):
    # Use db for database operations
    users = db.query(User).all()
    return users
```

## Authentication Middleware

All protected endpoints should:
1. Extract the `Authorization: Bearer <token>` header
2. Validate the token using `get_user_by_token(token)` from `auth.py`
3. Check the user's role using `check_role(user_role, allowed_roles)`
4. Return 401 if token is invalid or 403 if role is not allowed

```python
from fastapi import Header, HTTPException, Depends
from database import get_db, Session
from auth import get_user_by_token, check_role

def get_current_user(authorization: str = Header(...)):
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid token format")
    token = authorization[7:]
    user = get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user

def require_role(allowed_roles: list):
    def role_checker(current_user = Depends(get_current_user)):
        if not check_role(current_user.role, allowed_roles):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return current_user
    return role_checker
```

## Reference Number Format

When creating a new complaint, generate a unique reference number:
- Format: `CMP-YYYY-00001`
- Get the current year: `datetime.now().year`
- Count existing complaints for this year and increment

```python
from datetime import datetime

def generate_reference_number(db: Session) -> str:
    year = datetime.now().year
    count = db.query(Complaint).filter(
        Complaint.reference_number.like(f"CMP-{year}-%")
    ).count()
    return f"CMP-{year}-{count + 1:05d}"
```

## Status Flow

Valid statuses: `Submitted`, `Under Review`, `In Progress`, `Resolved`, `Rejected`

When changing status:
1. Always add a `StatusHistory` row with old_status, new_status, changed_by
2. Update the `status` column in `Complaint`
3. If status is `Resolved`, set `resolved_at` timestamp

```python
def update_complaint_status(complaint_id: int, new_status: str, user_id: int, db: Session):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    
    old_status = complaint.status
    complaint.status = new_status
    
    if new_status == "Resolved":
        complaint.resolved_at = datetime.utcnow()
    
    # Add status history
    history = StatusHistory(
        complaint_id=complaint_id,
        old_status=old_status,
        new_status=new_status,
        changed_by=user_id
    )
    db.add(history)
    db.commit()
    db.refresh(complaint)
    return complaint
```

## Common SQLAlchemy Patterns

### Query with filters
```python
# Basic query
users = db.query(User).all()

# With filter
user = db.query(User).filter(User.email == email).first()

# Multiple filters
complaints = db.query(Complaint).filter(
    Complaint.status == "Pending",
    Complaint.department_id == dept_id
).all()

# Date range
from datetime import datetime
complaints = db.query(Complaint).filter(
    Complaint.created_at >= date_from,
    Complaint.created_at <= date_to
).all()
```

### Create
```python
new_user = User(
    email="test@example.com",
    password_hash=hash_password("password123"),
    role="student"
)
db.add(new_user)
db.commit()
db.refresh(new_user)
```

### Update
```python
user = db.query(User).filter(User.id == user_id).first()
user.name = "New Name"
db.commit()
```

### Delete
```python
db.query(User).filter(User.id == user_id).delete()
db.commit()
```

### Relationships
```python
# Access related objects
complaint = db.query(Complaint).first()
print(complaint.department.name)
print(complaint.student.name)

# Filter by relationship
complaints = db.query(Complaint).join(Department).filter(
    Department.name == "IT/Internet"
).all()
```

### Pagination
```python
page = 1
limit = 10
offset = (page - 1) * limit
complaints = db.query(Complaint).offset(offset).limit(limit).all()
total = db.query(Complaint).count()
```

## Endpoints to Implement

### Authentication (`routes/auth.py`)

1. **POST /api/auth/login**
   - Request: `{email, password}`
   - Query user by email: `db.query(User).filter(User.email == email).first()`
   - Validate password using `verify_password()`
   - Create session using `create_session(user_id)`
   - Response: `{token, user: {id, email, role, name, student_id}}`

2. **POST /api/auth/logout**
   - Requires authentication
   - Delete session using `delete_session(token)`
   - Response: `{message: "Logged out"}`

3. **GET /api/auth/me**
   - Requires authentication
   - Response: user details

### Complaints (`routes/complaints.py`)

1. **POST /api/complaints/submit**
   - Requires: Student role
   - Request: ComplaintCreate model
   - Validate with Pydantic (subject min 5 chars, description min 20 chars)
   - Generate reference number using `generate_reference_number(db)`
   - Get suggested category using `suggest_categories(description)` from `text_analysis.py`
   - Create Complaint object and add to db
   - Response: `{reference_number, message}`

2. **GET /api/complaints/list**
   - Requires: Staff or Admin role
   - Query params: `department`, `category`, `status`, `date_from`, `date_to`, `page`, `limit`
   - Apply filters using SQLAlchemy filter()
   - Implement pagination with offset/limit
   - Response: `{complaints: [], total, page, limit}`

3. **GET /api/complaints/my**
   - Requires: Student role
   - Query params: `search` (keyword or reference number)
   - Return only complaints for the logged-in student
   - Response: `{complaints: []}`

4. **GET /api/complaints/{id}**
   - Requires authentication
   - Students can only view their own complaints
   - Staff/Admin can view any complaint
   - Include: complaint details, responses, status history using relationships
   - Response: `{complaint, responses, status_history}`

5. **PUT /api/complaints/{id}**
   - Requires: Staff or Admin role
   - Request: ComplaintUpdate (status, assigned_staff_id, category_id)
   - If status changes: add status_history row
   - If category_id changes: update final category
   - Response: `{message}`

6. **POST /api/complaints/{id}/response**
   - Requires: Staff or Admin role
   - Request: `{message}`
   - Create Response object and add to db
   - Response: `{message}`

7. **GET /api/complaints/{id}/similar**
   - Requires: Staff or Admin role
   - Use `find_similar(complaint_id)` from `text_analysis.py`
   - Response: `{similar_complaints: []}`

### Admin (`routes/admin.py`)

1. **GET /api/admin/users**
   - Requires: Admin role
   - Response: `{users: []}`

2. **POST /api/admin/users**
   - Requires: Admin role
   - Request: UserCreate
   - Hash password using `hash_password()`
   - Create User object and add to db
   - Response: `{message, user_id}`

3. **PUT /api/admin/users/{id}**
   - Requires: Admin role
   - Request: UserCreate (partial)
   - Update user
   - Response: `{message}`

4. **DELETE /api/admin/users/{id}**
   - Requires: Admin role
   - Soft delete or confirm action
   - Response: `{message}`

5. **GET /api/admin/departments**
   - Requires: Admin or Staff role
   - Response: `{departments: []}`

6. **POST /api/admin/departments**
   - Requires: Admin role
   - Request: `{name}`
   - Create Department object
   - Response: `{message, department_id}`

7. **PUT /api/admin/departments/{id}**
   - Requires: Admin role
   - Response: `{message}`

8. **DELETE /api/admin/departments/{id}**
   - Requires: Admin role
   - Response: `{message}`

9. **GET /api/admin/categories**
   - Requires: Admin or Staff role
   - Response: `{categories: []}`

10. **POST /api/admin/categories**
    - Requires: Admin role
    - Request: `{name}`
    - Create Category object
    - Response: `{message, category_id}`

11. **PUT /api/admin/categories/{id}**
    - Requires: Admin role
    - Response: `{message}`

12. **DELETE /api/admin/categories/{id}**
    - Requires: Admin role
    - Response: `{message}`

13. **GET /api/admin/categories/{id}/keywords**
    - Requires: Admin or Staff role
    - Query: `db.query(CategoryKeyword).filter(CategoryKeyword.category_id == id).all()`
    - Response: `{keywords: []}`

14. **POST /api/admin/categories/{id}/keywords**
    - Requires: Admin role
    - Request: `{keyword}`
    - Create CategoryKeyword object
    - Response: `{message}`

15. **DELETE /api/admin/keywords/{id}**
    - Requires: Admin role
    - Response: `{message}`

### Analytics (`routes/analytics.py`)

1. **GET /api/analytics/stats**
   - Requires: Staff or Admin role
   - Query params: `department`, `category`, `date_from`, `date_to`
   - Use SQLAlchemy count() and filter()
   - Return: total, resolved, unresolved, pending counts
   - Response: ComplaintStats model

2. **GET /api/analytics/departments**
   - Requires: Staff or Admin role
   - Query params: `date_from`, `date_to`
   - Use group by: `db.query(Complaint.department_id, func.count(Complaint.id)).group_by(Complaint.department_id).all()`
   - Return: complaints per department
   - Response: `{departments: []}`

3. **GET /api/analytics/categories**
   - Requires: Staff or Admin role
   - Query params: `date_from`, `date_to`
   - Use group by with category
   - Return: complaints per category
   - Response: `{categories: []}`

4. **GET /api/analytics/top-terms**
   - Requires: Staff or Admin role
   - Query params: `department`, `date_from`, `date_to`, `n`
   - Get complaint descriptions filtered by params
   - Use `top_terms()` from `text_analysis.py`
   - Response: `{terms: []}`

5. **GET /api/analytics/top-phrases**
   - Requires: Staff or Admin role
   - Query params: `department`, `date_from`, `date_to`, `n`
   - Use `get_top_phrases()` from `text_analysis.py`
   - Response: `{phrases: []}`

6. **GET /api/analytics/timeline**
   - Requires: Staff or Admin role
   - Query params: `period` (daily/weekly/monthly), `date_from`, `date_to`, `department`, `category`
   - Group by date and count
   - Return: complaints over time
   - Response: `{timeline: []}`

7. **GET /api/analytics/avg-resolution-time**
   - Requires: Staff or Admin role
   - Query params: `department`, `date_from`, `date_to`
   - Calculate average days between created_at and resolved_at
   - Response: `{avg_days}`

8. **GET /api/analytics/export**
   - Requires: Staff or Admin role
   - Query params: same as list endpoint
   - Use Python `csv` module to generate CSV
   - Return CSV file with headers
   - Response: CSV file

## Error Handling

- Return appropriate HTTP status codes:
  - 400: Bad Request (validation errors)
  - 401: Unauthorized (invalid/missing token)
  - 403: Forbidden (role not allowed)
  - 404: Not Found (resource doesn't exist)
  - 500: Internal Server Error

- Include error messages in response:
  ```python
  raise HTTPException(status_code=400, detail="Subject must be at least 5 characters")
  ```

## Overdue Complaints

A complaint is overdue if:
- Status is not "Resolved" or "Rejected"
- More than 7 days have passed since `created_at`

When returning complaint lists, add an `is_overdue` boolean field:

```python
from datetime import datetime, timedelta

def is_overdue(complaint: Complaint) -> bool:
    if complaint.status in ["Resolved", "Rejected"]:
        return False
    return (datetime.utcnow() - complaint.created_at).days > 7
```

## Registering Routes

After implementing the route files, update `main.py` to include them:

```python
from routes import auth, complaints, admin, analytics

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(complaints.router, prefix="/api/complaints", tags=["complaints"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["analytics"])
```

Each route file should define a router:
```python
from fastapi import APIRouter, Depends
from database import get_db, Session
from sqlalchemy.orm import Session

router = APIRouter()
```
