# Python Backend File Explanations

This document provides a detailed explanation of each file in the Python backend, including its purpose, functions, classes, and how it fits into the overall system.

---

## 1. main.py

**Purpose:** Entry point for the FastAPI application. Configures the app, middleware, and routes.

### Code Breakdown

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import connect_db, disconnect_db
from routes import auth, complaints, admin, analytics

app = FastAPI(title="University Feedback System API")
```

**What it does:**
- Imports FastAPI framework
- Imports CORS middleware for cross-origin requests
- Imports database connection functions
- Imports all route modules (auth, complaints, admin, analytics)
- Creates a FastAPI app instance with a title

### CORS Configuration

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

**What it does:**
- Enables Cross-Origin Resource Sharing (CORS)
- Allows requests from the frontend at `http://localhost:3000`
- Allows credentials (cookies, authorization headers)
- Allows all HTTP methods (GET, POST, PUT, DELETE, etc.)
- Allows all headers

**Why CORS is needed:** The frontend runs on port 3000, while the backend runs on port 8000. Without CORS, the browser would block these cross-origin requests for security reasons.

### Route Registration

```python
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(complaints.router, prefix="/api/complaints", tags=["complaints"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["analytics"])
```

**What it does:**
- Registers each router with a URL prefix
- Adds tags for automatic API documentation
- Creates the following base paths:
  - `/api/auth/*` - Authentication endpoints
  - `/api/complaints/*` - Complaint management
  - `/api/admin/*` - Admin management
  - `/api/analytics/*` - Analytics and reporting

### Lifecycle Events

```python
@app.on_event("startup")
async def startup():
    await connect_db()

@app.on_event("shutdown")
async def shutdown():
    await disconnect_db()
```

**What it does:**
- `startup`: Automatically connects to the database when the server starts
- `shutdown`: Automatically disconnects from the database when the server stops

**Why this is important:** Ensures database connections are properly managed throughout the application lifecycle.

### Root Endpoint

```python
@app.get("/")
def root():
    return {"message": "University Feedback System API"}
```

**What it does:**
- Provides a simple health check endpoint
- Returns a welcome message when accessing `http://localhost:8000/`

---

## 2. database.py

**Purpose:** Manages database connections and provides helper functions for common database operations.

### Code Breakdown

```python
from prisma import Client
from datetime import datetime, timezone

prisma = Client()

def get_prisma():
    """Get Prisma client instance."""
    return prisma
```

**What it does:**
- Creates a single Prisma Client instance (singleton pattern)
- Provides a function to access the client from other modules
- This ensures all database operations use the same connection pool

**Why singleton pattern:** Creating multiple Prisma clients can cause connection pool exhaustion and performance issues.

### Overdue Detection Function

```python
def is_overdue(complaint) -> bool:
    if complaint.status in ["Resolved", "Rejected"]:
        return False
    if complaint.resolved_at:
        return False
    if complaint.created_at:
        now = datetime.now(timezone.utc)
        created = complaint.created_at if complaint.created_at.tzinfo else complaint.created_at.replace(tzinfo=timezone.utc)
        delta = now - created
        return delta.days > 7
    return False
```

**What it does:**
- Checks if a complaint is overdue based on business rules
- Returns `False` if:
  - Status is "Resolved" or "Rejected" (closed complaints)
  - Has a `resolved_at` timestamp (already resolved)
- Returns `True` if:
  - Created more than 7 days ago
  - Not yet resolved
- Handles timezone conversion to ensure accurate comparison

**Business Rule:** A complaint is overdue if it hasn't been resolved within 7 days of submission.

### Connection Management

```python
async def connect_db():
    """Connect to database."""
    await prisma.connect()

async def disconnect_db():
    """Disconnect from database."""
    await prisma.disconnect()
```

**What it does:**
- `connect_db`: Opens connection to the SQLite database
- `disconnect_db`: Closes connection and releases resources
- Both are async functions to work with FastAPI's async/await pattern

**When called:**
- `connect_db`: Called on server startup (from main.py)
- `disconnect_db`: Called on server shutdown (from main.py)

---

## 3. auth.py

**Purpose:** Handles authentication and authorization logic, including password hashing, session management, and role-based access control.

### Code Breakdown

#### Password Hashing

```python
import hashlib
import secrets
from datetime import datetime, timedelta
from database import get_prisma

SALT = b'university_feedback_salt'

def hash_password(password: str) -> str:
    pwd_bytes = password.encode('utf-8')
    hash_obj = hashlib.pbkdf2_hmac('sha256', pwd_bytes, SALT, 100000)
    return hash_obj.hex()

def verify_password(password: str, password_hash: str) -> bool:
    return hash_password(password) == password_hash
```

**What it does:**
- `hash_password`: Converts plain text password to secure hash
  - Uses PBKDF2-HMAC-SHA256 algorithm
  - 100,000 iterations for key derivation (slow, prevents brute force)
  - Uses a constant salt (in production, use unique per-user salts)
  - Returns hexadecimal string of the hash
- `verify_password`: Verifies if password matches stored hash
  - Hashes the input password and compares with stored hash
  - Returns `True` if match, `False` otherwise

**Security Note:** PBKDF2 is a key derivation function designed to be slow, making brute-force attacks computationally expensive.

#### Session Management

```python
async def create_session(user_id: int) -> str:
    prisma = get_prisma()
    token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(hours=24)
    
    session = await prisma.session.create({
        "user_id": user_id,
        "token": token,
        "expires_at": expires_at
    })
    return token
```

**What it does:**
- Generates a cryptographically secure random token (32 bytes, URL-safe)
- Sets expiration to 24 hours from now
- Stores session in database with user_id, token, and expiration
- Returns the token to be sent to the client

**Token Properties:**
- 32 bytes = 256 bits of entropy
- URL-safe encoding (no special characters that break URLs)
- Unique per session
- Expires after 24 hours

```python
async def get_user_by_token(token: str):
    prisma = get_prisma()
    session = await prisma.session.find_first(
        where={
            "token": token,
            "expires_at": {"gt": datetime.utcnow()}
        },
        include={"user": True}
    )
    
    if session:
        return session.user
    return None
```

**What it does:**
- Looks up session by token in database
- Checks that token matches AND is not expired (`expires_at > now`)
- Includes related user data in the query
- Returns user object if valid session exists
- Returns `None` if token is invalid or expired

**Security:** This function validates both token authenticity and expiration.

```python
async def delete_session(token: str):
    """Delete a session (logout)."""
    prisma = get_prisma()
    await prisma.session.delete_many(where={"token": token})
```

**What it does:**
- Deletes the session from database by token
- Called when user logs out
- Uses `delete_many` to handle edge cases (though token should be unique)

#### Role-Based Access Control

```python
def check_role(user_role: str, allowed_roles: list) -> bool:
    return user_role in allowed_roles
```

**What it does:**
- Simple function to check if user's role is in the allowed list
- Returns `True` if authorized, `False` otherwise
- Used in route handlers to enforce permissions

**Example Usage:**
```python
if not check_role(current_user.role, ["staff", "admin"]):
    raise HTTPException(status_code=403, detail="Insufficient permissions")
```

---

## 4. models.py

**Purpose:** Defines Pydantic schemas for request validation and response serialization. These schemas ensure data integrity and provide automatic API documentation.

### Why Pydantic Schemas?

Pydantic schemas:
- Validate incoming request data
- Serialize outgoing response data
- Provide automatic type checking
- Generate OpenAPI/Swagger documentation
- Enable IDE autocomplete

### User Schemas

#### UserLogin (Login Request)
```python
class UserLogin(BaseModel):
    email: EmailStr
    password: str
```
**Purpose:** Validates login credentials
- `email`: Must be a valid email format
- `password`: Plain text password (will be hashed)

#### UserResponse (User Data Response)
```python
class UserResponse(BaseModel):
    id: int
    email: str
    role: str
    student_id: Optional[str] = None
    name: Optional[str] = None
    department_id: Optional[int] = None

    class Config:
        from_attributes = True
```
**Purpose:** Structure for returning user data (excludes password)
- `from_attributes = True`: Allows creating from ORM objects
- All fields are serializable to JSON
- Password is never included in responses

#### UserCreate (Create User Request)
```python
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    role: str
    student_id: Optional[str] = None
    name: Optional[str] = None
    department_id: Optional[int] = None
```
**Purpose:** Validates data when creating a new user
- Used by admin to add users to the system
- Password will be hashed before storage

#### UserUpdate (Update User Request)
```python
class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    password: Optional[str] = None
    role: Optional[str] = None
    student_id: Optional[str] = None
    name: Optional[str] = None
    department_id: Optional[int] = None
```
**Purpose:** Validates partial updates to user data
- All fields are optional (partial updates allowed)
- Only provided fields will be updated

### Department Schemas

#### DepartmentResponse
```python
class DepartmentResponse(BaseModel):
    id: int
    name: str
```
**Purpose:** Simple structure for department data

#### DepartmentCreate
```python
class DepartmentCreate(BaseModel):
    name: str
```
**Purpose:** Validates department creation (only name required)

#### DepartmentUpdate
```python
class DepartmentUpdate(BaseModel):
    name: str
```
**Purpose:** Validates department name updates

### Category Schemas

Similar to department schemas:
- `CategoryResponse`: For returning category data
- `CategoryCreate`: For creating categories
- `CategoryUpdate`: For updating categories

#### CategoryKeywordResponse
```python
class CategoryKeywordResponse(BaseModel):
    id: int
    category_id: int
    keyword: str
```
**Purpose:** Structure for keyword data

#### CategoryKeywordCreate
```python
class CategoryKeywordCreate(BaseModel):
    category_id: int
    keyword: str
```
**Purpose:** For adding keywords to categories

### Complaint Schemas

#### ComplaintCreate (Submit Complaint)
```python
class ComplaintCreate(BaseModel):
    type: str = Field(..., description="complaint, suggestion, or feedback")
    subject: str = Field(..., min_length=5)
    description: str = Field(..., min_length=20)
    department_id: Optional[int] = None
    student_id: str = Field(..., description="Student ID")
```
**Purpose:** Validates complaint submission
- `type`: Must be "complaint", "suggestion", or "feedback"
- `subject`: Minimum 5 characters
- `description`: Minimum 20 characters (encourages detailed descriptions)
- `department_id`: Optional assignment
- `student_id`: Required for tracking

**Field Validation:**
- `Field(..., ...)`: The ellipsis (`...`) means field is required
- `min_length`: Ensures minimum character count
- `description`: Documentation for API docs

#### ComplaintResponse
```python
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
```
**Purpose:** Complete complaint data structure
- Includes all complaint fields
- `is_overdue`: Computed field (not in database)
- Returns both manual and AI-suggested categories

#### ComplaintUpdate
```python
class ComplaintUpdate(BaseModel):
    status: Optional[str] = None
    assigned_staff_id: Optional[int] = None
    category_id: Optional[int] = None
```
**Purpose:** Validates complaint updates by staff
- All fields optional (partial updates)
- Staff can change status, assign staff, or set category

### Response Schemas

#### ResponseCreate
```python
class ResponseCreate(BaseModel):
    message: str = Field(..., min_length=1)
```
**Purpose:** Validates staff response to complaint
- Message must be at least 1 character

#### ResponseResponse
```python
class ResponseResponse(BaseModel):
    id: int
    complaint_id: int
    staff_id: int
    message: str
    created_at: datetime
```
**Purpose:** Structure for returning response data

### Status History Schemas

#### StatusHistoryResponse
```python
class StatusHistoryResponse(BaseModel):
    id: int
    complaint_id: int
    old_status: Optional[str]
    new_status: str
    changed_by: int
    changed_at: datetime
```
**Purpose:** Structure for status change history
- Tracks who changed status and when
- `old_status` is null for initial status

### Analytics Schemas

#### ComplaintStats
```python
class ComplaintStats(BaseModel):
    total: int
    resolved: int
    unresolved: int
    pending: int
    overdue: int
```
**Purpose:** High-level complaint statistics

#### DepartmentStats / CategoryStats
```python
class DepartmentStats(BaseModel):
    department_id: int
    department_name: str
    count: int
```
**Purpose:** Statistics grouped by department or category

#### TopTerm
```python
class TopTerm(BaseModel):
    term: str
    count: int
```
**Purpose:** Most frequently reported terms

#### TimeSeriesData
```python
class TimeSeriesData(BaseModel):
    date: str
    received: int
    resolved: int
```
**Purpose:** Timeline data for received vs resolved over time

### Text Analysis Schemas

#### CategorySuggestion
```python
class CategorySuggestion(BaseModel):
    category_id: int
    category_name: str
    matching_keywords: List[str]
```
**Purpose:** AI-suggested category with matched keywords

#### SimilarComplaint
```python
class SimilarComplaint(BaseModel):
    complaint_id: int
    reference_number: str
    subject: str
    score: float
    shared_words: List[str]
```
**Purpose:** Similar complaint with similarity score and shared words

---

## 5. text_analysis.py

**Purpose:** Provides text analysis capabilities for automatic categorization and similar complaint detection.

### Code Breakdown

#### Stop Words List

```python
STOP_WORDS = {
    'a', 'an', 'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
    'of', 'with', 'by', 'from', 'is', 'are', 'was', 'were', 'be', 'been',
    # ... (70+ common words)
    'complaint', 'feedback', 'suggestion', 'issue', 'problem', 'help', 'thank', 'thanks'
}
```

**What it does:**
- Defines common words to ignore during text analysis
- Includes articles, prepositions, pronouns, and domain-specific words
- Removing these improves analysis quality by focusing on meaningful terms

**Why domain-specific words:** Words like "complaint" and "feedback" appear in every complaint but don't help categorize them.

#### Text Cleaning Function

```python
def clean_text(text: str) -> List[str]:
    """Clean text: lowercase, remove punctuation, remove stop words."""
    text = text.lower()
    text = re.sub(r'[^\w\s]', ' ', text)
    words = text.split()
    words = [word for word in words if word not in STOP_WORDS and len(word) > 2]
    return words
```

**What it does:**
1. **Lowercase:** Converts text to lowercase (WiFi = wifi)
2. **Remove punctuation:** Uses regex to replace non-word characters with spaces
   - `r'[^\w\s]'` matches anything that's not a word character or whitespace
3. **Split into words:** Breaks text into individual words
4. **Filter stop words:** Removes words in STOP_WORDS set
5. **Filter short words:** Removes words shorter than 3 characters
6. Returns cleaned list of meaningful words

**Example:**
- Input: "The WiFi in the lab keeps dropping!"
- Output: `['wifi', 'lab', 'keeps', 'dropping']`

#### Top Terms Extraction

```python
def top_terms(complaints: List[str], n: int = 10) -> List[Tuple[str, int]]:
    """Get top n terms from a list of complaint texts."""
    all_words = []
    for complaint in complaints:
        words = clean_text(complaint)
        all_words.extend(words)
    
    counter = Counter(all_words)
    return counter.most_common(n)
```

**What it does:**
- Takes a list of complaint descriptions
- Cleans each complaint and extracts words
- Counts frequency of each word across all complaints
- Returns top `n` most common words with their counts

**Use Case:** Analytics dashboard showing most frequently reported issues (e.g., "wifi" appears 25 times).

**Example Output:**
```python
[('wifi', 25), ('ac', 18), ('network', 15), ('food', 12)]
```

#### Category Suggestion

```python
async def suggest_categories(text: str) -> List[Dict]:
    """Suggest categories based on keyword matching."""
    words = set(clean_text(text))
    
    prisma = get_prisma()
    categories = await prisma.category.find_many(include={"keywords": True})
    
    category_matches = []
    for category in categories:
        keywords = [kw.keyword.lower() for kw in category.keywords]
        matching_keywords = [kw for kw in keywords if kw in words]
        
        if matching_keywords:
            category_matches.append({
                'category_id': category.id,
                'category_name': category.name,
                'matching_keywords': matching_keywords,
                'match_count': len(matching_keywords)
            })
    
    category_matches.sort(key=lambda x: x['match_count'], reverse=True)
    return category_matches[:2]
```

**What it does:**
1. **Extract words:** Cleans input text and converts to set (for fast lookup)
2. **Fetch categories:** Gets all categories with their keywords from database
3. **Match keywords:** For each category, checks how many of its keywords appear in the text
4. **Score categories:** Counts matching keywords per category
5. **Sort and return:** Sorts by match count (highest first) and returns top 2

**Example:**
- Input: "The WiFi in the computer lab is not working"
- Keywords for "IT/Internet": ["wifi", "network", "internet", "connection"]
- Keywords for "Infrastructure": ["building", "room", "ac", "power"]
- Matches: "IT/Internet" matches ["wifi"] → score 1
- Returns: `[{'category_id': 2, 'category_name': 'IT/Internet', 'matching_keywords': ['wifi'], 'match_count': 1}]`

**Use Case:** When a student submits a complaint, automatically suggest a category to staff.

#### Similar Complaint Detection (Jaccard Similarity)

```python
async def find_similar(complaint_id: int, threshold: float = 0.3) -> List[Dict]:
    """Find similar complaints using Jaccard similarity."""
    prisma = get_prisma()
    target = await prisma.complaint.find_unique(where={"id": complaint_id})
    
    if not target:
        return []
    
    target_words = set(clean_text(target.description))
    
    complaints = await prisma.complaint.find_many(where={"id": {"not": complaint_id}})
    
    similar = []
    for comp in complaints:
        comp_words = set(clean_text(comp.description))
        
        # Jaccard similarity: intersection / union
        intersection = target_words & comp_words
        union = target_words | comp_words
        
        if len(union) > 0:
            similarity = len(intersection) / len(union)
            if similarity >= threshold:
                similar.append({
                    'complaint_id': comp.id,
                    'reference_number': comp.reference_number,
                    'subject': comp.subject,
                    'score': similarity,
                    'shared_words': list(intersection)
                })
    
    similar.sort(key=lambda x: x['score'], reverse=True)
    return similar
```

**What it does:**
1. **Get target complaint:** Fetches the complaint to find similar ones for
2. **Extract words:** Cleans and converts description to set of words
3. **Compare with all complaints:** Iterates through all other complaints
4. **Calculate Jaccard similarity:**
   - Intersection: words shared between both complaints
   - Union: all unique words in both complaints
   - Similarity = intersection / union (0.0 to 1.0)
5. **Filter by threshold:** Only keeps complaints with similarity ≥ 0.3
6. **Sort by score:** Returns results sorted by similarity (highest first)

**Jaccard Similarity Formula:**
```
similarity = |A ∩ B| / |A ∪ B|
```
Where:
- `A` = words in target complaint
- `B` = words in comparison complaint
- `∩` = intersection (shared words)
- `∪` = union (all unique words)

**Example:**
- Target: "WiFi not working in lab" → {wifi, working, lab}
- Comparison: "WiFi slow in computer lab" → {wifi, slow, computer, lab}
- Intersection: {wifi, lab} → 2 words
- Union: {wifi, working, lab, slow, computer} → 5 words
- Similarity: 2/5 = 0.4 (40% similar)

**Use Case:** When staff view a complaint, show similar historical complaints to help with resolution.

#### Top Phrases Extraction

```python
def get_top_phrases(complaints: List[str], n: int = 10) -> List[Tuple[str, int]]:
    """Get top repeated 2-word phrases."""
    all_phrases = []
    for complaint in complaints:
        words = clean_text(complaint)
        phrases = [f"{words[i]} {words[i+1]}" for i in range(len(words) - 1)]
        all_phrases.extend(phrases)
    
    counter = Counter(all_phrases)
    return counter.most_common(n)
```

**What it does:**
- Extracts 2-word phrases (bigrams) from complaint descriptions
- Counts frequency of each phrase
- Returns top `n` most common phrases

**Example:**
- Input: "WiFi connection drops", "WiFi speed slow"
- Phrases: ["wifi connection", "connection drops", "wifi speed", "speed slow"]
- Output: `[('wifi connection', 1), ('connection drops', 1), ('wifi speed', 1), ('speed slow', 1)]`

**Use Case:** Analytics to identify common issue patterns (e.g., "wifi connection" appears frequently).

---

## 6. routes/auth.py

**Purpose:** Handles authentication-related API endpoints: login, logout, and getting current user info.

### Code Breakdown

#### Dependency: get_current_user

```python
async def get_current_user(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header required")
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid token format")
    token = authorization[7:]
    user = await get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user
```

**What it does:**
- A FastAPI dependency function that validates authentication
- Extracts token from `Authorization` header
- Validates token format (must be "Bearer <token>")
- Looks up user by token in database
- Returns user object if valid, raises 401 if invalid

**How it's used:**
```python
@router.get("/some-protected-endpoint")
async def protected_endpoint(current_user = Depends(get_current_user)):
    # current_user is now the authenticated user
    return {"message": f"Hello, {current_user.name}"}
```

**Security Benefits:**
- Centralized authentication logic
- Reusable across all protected endpoints
- Automatic 401 errors for unauthorized requests

#### POST /login

```python
@router.post("/login")
async def login(credentials: UserLogin):
    prisma = get_prisma()
    user = await prisma.user.find_unique(where={"email": credentials.email})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    if not verify_password(credentials.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    token = await create_session(user.id)
    
    return {
        "token": token,
        "user": {
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "student_id": user.student_id,
            "name": user.name,
            "department_id": user.department_id
        }
    }
```

**What it does:**
1. **Find user:** Looks up user by email in database
2. **Verify password:** Compares provided password with stored hash
3. **Create session:** Generates and stores session token
4. **Return response:** Returns token and user data

**Error Handling:**
- Returns generic "Invalid email or password" for both "user not found" and "wrong password"
- This prevents username enumeration attacks

**Response Format:**
```json
{
  "token": "abc123xyz...",
  "user": {
    "id": 1,
    "email": "student@university.edu",
    "role": "student",
    "student_id": "STU001",
    "name": "John Doe",
    "department_id": null
  }
}
```

#### POST /logout

```python
@router.post("/logout")
async def logout(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header required")
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid token format")
    token = authorization[7:]
    await delete_session(token)
    return {"message": "Logged out successfully"}
```

**What it does:**
1. **Extract token:** Gets token from Authorization header
2. **Delete session:** Removes session from database
3. **Return success:** Confirms logout

**Note:** This endpoint doesn't validate the token before deletion (unlike `get_current_user`). This allows logout even if token is expired.

#### GET /me

```python
@router.get("/me")
async def me(current_user = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "role": current_user.role,
        "student_id": current_user.student_id,
        "name": current_user.name,
        "department_id": current_user.department_id
    }
```

**What it does:**
- Returns current authenticated user's information
- Uses `get_current_user` dependency to ensure authentication
- Simple endpoint for frontend to get user details

**Use Case:** Frontend calls this on page load to determine user role and customize UI accordingly.

---

## 7. routes/complaints.py

**Purpose:** Handles all complaint-related API endpoints: submit, list, view, update, respond, and find similar.

### Code Breakdown

#### Helper: generate_reference_number

```python
async def generate_reference_number():
    prisma = get_prisma()
    year = datetime.now().year
    count = await prisma.complaint.count(
        where={
            "reference_number": {"startswith": f"CMP-{year}-"}
        }
    )
    return f"CMP-{year}-{count + 1:05d}"
```

**What it does:**
- Generates unique reference numbers for complaints
- Format: `CMP-YYYY-#####` (e.g., CMP-2026-00123)
- Counts existing complaints for current year
- Pads number with leading zeros (5 digits)

**Example:**
- First complaint of 2026: CMP-2026-00001
- 123rd complaint of 2026: CMP-2026-00123

#### Helper: update_complaint_status

```python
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
```

**What it does:**
1. **Fetch complaint:** Gets current complaint state
2. **Calculate resolved_at:** Sets timestamp if status is "Resolved"
3. **Update complaint:** Changes status and resolved_at
4. **Record history:** Creates status history entry
5. **Return updated complaint:** Fetches and returns updated data

**Status History Tracking:**
- Records who changed the status (`changed_by`)
- Records what the old and new status were
- Records when the change happened
- Enables audit trail for compliance

#### POST /submit

```python
@router.post("/submit")
async def submit_complaint(
    data: ComplaintCreate,
    current_user = Depends(get_current_user)
):
    prisma = get_prisma()
    reference_number = await generate_reference_number()
    
    category_suggestions = await suggest_categories(data.description)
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
```

**What it does:**
1. **Generate reference:** Creates unique reference number
2. **Suggest category:** Uses text analysis to auto-suggest category
3. **Create complaint:** Stores complaint in database
4. **Return response:** Returns reference number and success message

**AI Integration:**
- Calls `suggest_categories()` from text_analysis.py
- Stores suggested category separately from manual category
- Staff can review and accept/reject the suggestion

**Response:**
```json
{
  "reference_number": "CMP-2026-00123",
  "message": "Complaint submitted successfully"
}
```

#### GET /list

```python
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
            # ... all fields
            "is_overdue": is_overdue(comp)
        }
        result.append(comp_dict)
    
    return {
        "complaints": result,
        "total": total,
        "page": page,
        "limit": limit
    }
```

**What it does:**
1. **Check permissions:** Only staff and admin can list all complaints
2. **Build filters:** Constructs where clause based on query parameters
3. **Paginate:** Calculates skip for pagination
4. **Fetch complaints:** Queries database with filters and pagination
5. **Add computed fields:** Adds `is_overdue` to each complaint
6. **Return paginated response:** Returns complaints with metadata

**Query Parameters:**
- `department`: Filter by department ID
- `category`: Filter by category ID
- `status`: Filter by status
- `date_from`: Filter complaints after this date
- `date_to`: Filter complaints before this date
- `page`: Page number (default: 1)
- `limit`: Items per page (default: 10)

**Pagination Logic:**
- `skip = (page - 1) * limit`
- Page 1: skip 0, take 10
- Page 2: skip 10, take 10
- Page 3: skip 20, take 10

#### GET /my

```python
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
            # ... all fields
            "is_overdue": is_overdue(comp)
        }
        result.append(comp_dict)
    
    return {"complaints": result}
```

**What it does:**
1. **Check role:** Only students can use this endpoint
2. **Filter by user:** Fetches only current user's complaints
3. **Search:** If search provided, filters by reference number or subject
4. **Return complaints:** Returns list with computed `is_overdue`

**Use Case:** Students viewing their own complaint history.

#### GET /{complaint_id}

```python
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
        "complaint": { /* ... */ },
        "responses": [ /* ... */ ],
        "status_history": [ /* ... */ ]
    }
```

**What it does:**
1. **Fetch complaint:** Gets complaint with related responses and status history
2. **Check ownership:** Students can only view their own complaints
3. **Return full details:** Returns complaint, responses, and status history

**Authorization Logic:**
- Staff/admin: Can view any complaint
- Students: Can only view their own complaints

#### PUT /{complaint_id}

```python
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
```

**What it does:**
1. **Check permissions:** Only staff and admin can update
2. **Build update data:** Only includes provided fields
3. **Update complaint:** Updates assigned_staff_id and category_id
4. **Update status:** If status changed, calls helper to track history
5. **Return success:** Confirms update

**Partial Updates:**
- Only updates fields that are provided
- Allows updating just status, just assignment, or both

#### POST /{complaint_id}/response

```python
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
```

**What it does:**
1. **Check permissions:** Only staff and admin can respond
2. **Verify complaint:** Ensures complaint exists
3. **Create response:** Stores response with staff_id
4. **Return success:** Confirms response added

**Use Case:** Staff responding to student complaints with updates or resolution information.

#### GET /{complaint_id}/similar

```python
@router.get("/{complaint_id}/similar")
async def get_similar_complaints(
    complaint_id: int,
    current_user = Depends(get_current_user)
):
    if not check_role(current_user.role, ["staff", "admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    similar = await find_similar(complaint_id)
    
    return {"similar_complaints": similar}
```

**What it does:**
1. **Check permissions:** Only staff and admin can view similar complaints
2. **Find similar:** Calls text analysis function
3. **Return results:** Returns list of similar complaints

**Use Case:** When handling a complaint, staff can see similar historical complaints to help with resolution.

---

## 8. routes/admin.py

**Purpose:** Handles administrative management endpoints: users, departments, categories, and keywords.

### Code Breakdown

#### User Management

##### GET /users

```python
@router.get("/users")
async def get_users(current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    users = await prisma.user.find_many()
    return {
        "users": [
            {
                "id": u.id,
                "email": u.email,
                "role": u.role,
                "student_id": u.student_id,
                "name": u.name,
                "department_id": u.department_id
            }
            for u in users
        ]
    }
```

**What it does:**
- Lists all users in the system
- Admin-only endpoint
- Excludes password hashes from response

##### POST /users

```python
@router.post("/users")
async def create_user(data: UserCreate, current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    existing_user = await prisma.user.find_unique(where={"email": data.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already exists")
    
    user = await prisma.user.create({
        "email": data.email,
        "password_hash": hash_password(data.password),
        "role": data.role,
        "student_id": data.student_id,
        "name": data.name,
        "department_id": data.department_id
    })
    
    return {"message": "User created successfully", "user_id": user.id}
```

**What it does:**
1. **Check permissions:** Admin-only
2. **Check duplicates:** Ensures email is unique
3. **Hash password:** Securely hashes password before storage
4. **Create user:** Stores user in database
5. **Return success:** Returns new user ID

##### PUT /users/{user_id}

```python
@router.put("/users/{user_id}")
async def update_user(user_id: int, data: UserUpdate, current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    user = await prisma.user.find_unique(where={"id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    update_data = {}
    if data.email is not None:
        update_data["email"] = data.email
    if data.password is not None:
        update_data["password_hash"] = hash_password(data.password)
    if data.role is not None:
        update_data["role"] = data.role
    if data.student_id is not None:
        update_data["student_id"] = data.student_id
    if data.name is not None:
        update_data["name"] = data.name
    if data.department_id is not None:
        update_data["department_id"] = data.department_id
    
    await prisma.user.update(where={"id": user_id}, data=update_data)
    
    return {"message": "User updated successfully"}
```

**What it does:**
1. **Check permissions:** Admin-only
2. **Verify user exists:** Returns 404 if not found
3. **Build update data:** Only includes provided fields
4. **Hash password if provided:** Re-hashes if password is being changed
5. **Update user:** Applies changes to database

##### DELETE /users/{user_id}

```python
@router.delete("/users/{user_id}")
async def delete_user(user_id: int, current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    user = await prisma.user.find_unique(where={"id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    await prisma.user.delete(where={"id": user_id})
    
    return {"message": "User deleted successfully"}
```

**What it does:**
- Deletes a user from the system
- Admin-only
- Cascades to related data (based on Prisma schema relations)

#### Department Management

##### GET /departments

```python
@router.get("/departments")
async def get_departments(current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin", "staff", "student"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    departments = await prisma.department.find_many()
    return {
        "departments": [
            {"id": d.id, "name": d.name}
            for d in departments
        ]
    }
```

**What it does:**
- Lists all departments
- Available to all authenticated users
- Used for dropdowns in complaint submission

##### POST /departments, PUT /departments/{id}, DELETE /departments/{id}

Standard CRUD operations for departments (admin-only):
- Create: Checks for duplicate names
- Update: Modifies department name
- Delete: Removes department (with cascade to related data)

#### Category Management

##### GET /categories

```python
@router.get("/categories")
async def get_categories(current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin", "staff"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    categories = await prisma.category.find_many()
    return {
        "categories": [
            {"id": c.id, "name": c.name}
            for c in categories
        ]
    }
```

**What it does:**
- Lists all categories
- Staff and admin only
- Used for manual category assignment

##### POST /categories, PUT /categories/{id}, DELETE /categories/{id}

Standard CRUD operations for categories (admin-only):
- Create: Checks for duplicate names
- Update: Modifies category name
- Delete: Removes category

#### Keyword Management

##### GET /categories/{category_id}/keywords

```python
@router.get("/categories/{category_id}/keywords")
async def get_category_keywords(category_id: int, current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin", "staff"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    keywords = await prisma.categorykeyword.find_many(where={"category_id": category_id})
    return {
        "keywords": [
            {"id": k.id, "category_id": k.category_id, "keyword": k.keyword}
            for k in keywords
        ]
    }
```

**What it does:**
- Lists keywords for a specific category
- Staff and admin only
- Used for viewing/editing category keywords

##### POST /categories/{category_id}/keywords

```python
@router.post("/categories/{category_id}/keywords")
async def add_category_keyword(category_id: int, data: CategoryKeywordCreate, current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    category = await prisma.category.find_unique(where={"id": category_id})
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    
    keyword = await prisma.categorykeyword.create({
        "category_id": category_id,
        "keyword": data.keyword
    })
    
    return {"message": "Keyword added successfully"}
```

**What it does:**
- Adds a keyword to a category
- Admin-only
- Keywords are used for automatic category suggestion

##### DELETE /keywords/{keyword_id}

```python
@router.delete("/keywords/{keyword_id}")
async def delete_keyword(keyword_id: int, current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    keyword = await prisma.categorykeyword.find_unique(where={"id": keyword_id})
    if not keyword:
        raise HTTPException(status_code=404, detail="Keyword not found")
    
    await prisma.categorykeyword.delete(where={"id": keyword_id})
    
    return {"message": "Keyword deleted successfully"}
```

**What it does:**
- Removes a keyword from a category
- Admin-only

---

## 9. routes/analytics.py

**Purpose:** Provides analytics and reporting endpoints for complaint statistics, trends, and exports.

### Code Breakdown

#### GET /stats

```python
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
```

**What it does:**
1. **Check permissions:** Staff and admin only
2. **Apply filters:** Filters by department, category, date range
3. **Calculate statistics:**
   - `total`: All complaints
   - `resolved`: Status is "Resolved"
   - `unresolved`: Not "Resolved" or "Rejected"
   - `pending`: "Submitted", "Under Review", or "In Progress"
   - `overdue`: Using `is_overdue()` helper
4. **Return stats:** Returns aggregated counts

**Use Case:** Dashboard overview showing complaint status breakdown.

#### GET /departments

```python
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
```

**What it does:**
1. **Fetch complaints:** With department relations included
2. **Group by department:** Counts complaints per department
3. **Return stats:** Returns department names and counts

**Use Case:** Bar chart showing complaints by department.

#### GET /categories

Similar to department stats but groups by category.

#### GET /top-terms

```python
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
```

**What it does:**
1. **Fetch complaints:** With optional filters
2. **Extract descriptions:** Gets all complaint descriptions
3. **Call text analysis:** Uses `top_terms()` from text_analysis.py
4. **Return results:** Returns top n terms with counts

**Use Case:** Analytics dashboard showing most frequently reported issues.

#### GET /top-phrases

Similar to top-terms but returns 2-word phrases instead of single words.

#### GET /timeline

```python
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
```

**What it does:**
1. **Fetch complaints:** With optional filters
2. **Group by period:**
   - Daily: "YYYY-MM-DD"
   - Weekly: "YYYY-WWW" (week number)
   - Monthly: "YYYY-MM"
3. **Count received and resolved:** For each time period
4. **Sort by date:** Returns chronological order
5. **Return timeline:** Date, received count, resolved count

**Use Case:** Line chart showing complaint volume over time.

#### GET /avg-resolution-time

```python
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
```

**What it does:**
1. **Filter resolved complaints:** Only resolved complaints with resolution date
2. **Calculate days:** Difference between created_at and resolved_at
3. **Calculate average:** Sum of days / count
4. **Return average:** Rounded to 2 decimal places

**Use Case:** KPI showing average time to resolve complaints.

#### GET /export

```python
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
```

**What it does:**
1. **Fetch complaints:** With optional filters
2. **Create CSV writer:** Using Python's csv module
3. **Write header:** Column names
4. **Write rows:** One row per complaint
5. **Stream response:** Returns as downloadable CSV file

**Response Headers:**
- `Content-Type: text/csv`
- `Content-Disposition: attachment; filename=complaints_export.csv`

**Use Case:** Admin exporting complaint data for reporting or analysis.

---

## 10. prisma/schema.prisma

**Purpose:** Defines the database schema using Prisma's schema language. This file describes all tables, relationships, and constraints.

### Code Breakdown

#### Generator Configuration

```prisma
generator client {
  provider = "prisma-client-py"
}
```

**What it does:**
- Specifies that the Prisma Client for Python should be generated
- When you run `npx prisma generate`, it creates Python bindings

#### Datasource Configuration

```prisma
datasource db {
  provider = "sqlite"
  url      = env("DATABASE_URL")
}
```

**What it does:**
- Specifies SQLite as the database provider
- Uses environment variable `DATABASE_URL` for connection string
- Example: `DATABASE_URL="file:./prisma/feedback_system.db"`

**Why SQLite:**
- Lightweight, file-based database
- No separate database server needed
- Great for development and small applications
- Easy to backup (just copy the file)

#### User Model

```prisma
model User {
  id            Int         @id @default(autoincrement())
  email         String      @unique
  password_hash String
  role          String
  student_id    String?
  name          String?
  department_id Int?
  created_at    DateTime    @default(now())
  
  department            Department?      @relation("UserDepartment", fields: [department_id], references: [id])
  assigned_complaints   Complaint[]      @relation("AssignedStaff")
  responses             Response[]
  status_changes        StatusHistory[]  @relation("ChangedBy")
  student_complaints     Complaint[]      @relation("Student")
  sessions              Session[]
}
```

**What it does:**
- Defines the User table structure
- **Fields:**
  - `id`: Primary key, auto-incrementing
  - `email`: Unique email address
  - `password_hash`: PBKDF2 hashed password
  - `role`: "student", "staff", or "admin"
  - `student_id`: Optional university student ID
  - `name`: Optional full name
  - `department_id`: Optional foreign key to Department
  - `created_at`: Timestamp, defaults to now
- **Relations:**
  - `department`: User belongs to a department (optional)
  - `assigned_complaints`: User (staff) can be assigned complaints
  - `responses`: User (staff) can respond to complaints
  - `status_changes`: User can change complaint status
  - `student_complaints`: User (student) can submit complaints
  - `sessions`: User can have multiple active sessions

**Prisma Attributes:**
- `@id`: Marks as primary key
- `@default(autoincrement())`: Auto-increment on create
- `@unique`: Enforces uniqueness
- `?`: Optional field (nullable)

#### Department Model

```prisma
model Department {
  id         Int         @id @default(autoincrement())
  name       String      @unique
  
  users      User[]      @relation("UserDepartment")
  complaints Complaint[]
}
```

**What it does:**
- Defines the Department table
- **Fields:**
  - `id`: Primary key
  - `name`: Unique department name
- **Relations:**
  - `users`: Department has many users
  - `complaints`: Department has many complaints

#### Category Model

```prisma
model Category {
  id          Int             @id @default(autoincrement())
  name        String          @unique
  
  keywords    CategoryKeyword[]
  category_complaints     Complaint[] @relation("Category")
  suggested_complaints     Complaint[] @relation("SuggestedCategory")
}
```

**What it does:**
- Defines the Category table
- **Fields:**
  - `id`: Primary key
  - `name`: Unique category name
- **Relations:**
  - `keywords`: Category has many keywords
  - `category_complaints`: Manual category assignment
  - `suggested_complaints`: AI-suggested category assignment

**Two Relations to Complaint:**
- Staff can manually assign a category
- AI can suggest a category (stored separately)

#### CategoryKeyword Model

```prisma
model CategoryKeyword {
  id         Int      @id @default(autoincrement())
  category_id Int
  keyword    String
  
  category   Category @relation(fields: [category_id], references: [id])
  
  @@unique([category_id, keyword])
}
```

**What it does:**
- Defines the CategoryKeyword table (junction table)
- **Fields:**
  - `id`: Primary key
  - `category_id`: Foreign key to Category
  - `keyword`: Keyword string
- **Relations:**
  - `category`: Belongs to a category
- **Constraints:**
  - `@@unique([category_id, keyword])`: Same keyword can't be added twice to same category

**Use Case:** Keywords are used for automatic category suggestion (e.g., "wifi" → "IT/Internet").

#### Complaint Model

```prisma
model Complaint {
  id                   Int             @id @default(autoincrement())
  reference_number     String          @unique
  student_id           Int
  department_id        Int?
  category_id          Int?
  suggested_category_id Int?
  type                 String
  subject              String
  description          String
  status               String          @default("Submitted")
  assigned_staff_id    Int?
  created_at           DateTime        @default(now())
  resolved_at          DateTime?
  
  student              User             @relation("Student", fields: [student_id], references: [id])
  department           Department?      @relation(fields: [department_id], references: [id])
  category             Category?        @relation("Category", fields: [category_id], references: [id])
  suggested_category   Category?        @relation("SuggestedCategory", fields: [suggested_category_id], references: [id])
  assigned_staff       User?            @relation("AssignedStaff", fields: [assigned_staff_id], references: [id])
  responses            Response[]
  status_history       StatusHistory[]
}
```

**What it does:**
- Defines the Complaint table (main entity)
- **Fields:**
  - `id`: Primary key
  - `reference_number`: Unique reference (e.g., CMP-2026-00123)
  - `student_id`: Foreign key to User (student who submitted)
  - `department_id`: Optional department assignment
  - `category_id`: Manual category assignment
  - `suggested_category_id`: AI-suggested category
  - `type`: "complaint", "suggestion", or "feedback"
  - `subject`: Short subject line
  - `description`: Detailed description
  - `status`: Status workflow (default: "Submitted")
  - `assigned_staff_id`: Staff member assigned
  - `created_at`: Submission timestamp
  - `resolved_at`: Resolution timestamp
- **Relations:**
  - `student`: Belongs to a student
  - `department`: Belongs to a department (optional)
  - `category`: Manually assigned category (optional)
  - `suggested_category`: AI-suggested category (optional)
  - `assigned_staff`: Assigned staff member (optional)
  - `responses`: Has many responses
  - `status_history`: Has many status changes

#### Response Model

```prisma
model Response {
  id           Int      @id @default(autoincrement())
  complaint_id Int
  staff_id     Int
  message      String
  created_at   DateTime @default(now())
  
  complaint    Complaint @relation(fields: [complaint_id], references: [id], onDelete: Cascade)
  staff        User      @relation(fields: [staff_id], references: [id])
}
```

**What it does:**
- Defines the Response table
- **Fields:**
  - `id`: Primary key
  - `complaint_id`: Foreign key to Complaint
  - `staff_id`: Foreign key to User (staff)
  - `message`: Response message
  - `created_at`: Timestamp
- **Relations:**
  - `complaint`: Belongs to a complaint
  - `staff`: Written by a staff member
- **Cascade Delete:**
  - `onDelete: Cascade`: If complaint is deleted, responses are also deleted

#### StatusHistory Model

```prisma
model StatusHistory {
  id          Int      @id @default(autoincrement())
  complaint_id Int
  old_status  String?
  new_status  String
  changed_by  Int
  changed_at  DateTime @default(now())
  
  complaint   Complaint @relation(fields: [complaint_id], references: [id], onDelete: Cascade)
  changed_by_user User @relation("ChangedBy", fields: [changed_by], references: [id])
}
```

**What it does:**
- Defines the StatusHistory table (audit trail)
- **Fields:**
  - `id`: Primary key
  - `complaint_id`: Foreign key to Complaint
  - `old_status`: Previous status (null for initial)
  - `new_status`: New status
  - `changed_by`: User ID who made the change
  - `changed_at`: Timestamp
- **Relations:**
  - `complaint`: Belongs to a complaint
  - `changed_by_user`: Changed by a user
- **Cascade Delete:**
  - If complaint is deleted, history is also deleted

**Use Case:** Compliance audit trail showing who changed status and when.

#### Session Model

```prisma
model Session {
  id         Int      @id @default(autoincrement())
  user_id    Int
  token      String   @unique
  created_at DateTime @default(now())
  expires_at DateTime
  
  user       User     @relation(fields: [user_id], references: [id])
}
```

**What it does:**
- Defines the Session table
- **Fields:**
  - `id`: Primary key
  - `user_id`: Foreign key to User
  - `token`: Unique session token
  - `created_at`: Session creation timestamp
  - `expires_at`: Session expiration timestamp
- **Relations:**
  - `user`: Belongs to a user

**Use Case:** Stores active user sessions for authentication.

### Schema Relationships Summary

```
User
  ├── 1:N → Department (UserDepartment)
  ├── 1:N → Complaint (Student - student submits)
  ├── 1:N → Complaint (AssignedStaff - staff assigned)
  ├── 1:N → Response (staff responds)
  ├── 1:N → StatusHistory (user changes status)
  └── 1:N → Session (user sessions)

Department
  ├── 1:N → User (UserDepartment)
  └── 1:N → Complaint

Category
  ├── 1:N → CategoryKeyword
  ├── 1:N → Complaint (Category - manual assignment)
  └── 1:N → Complaint (SuggestedCategory - AI suggestion)

CategoryKeyword
  └── N:1 → Category

Complaint
  ├── N:1 → User (Student)
  ├── N:1 → Department
  ├── N:1 → Category (Category)
  ├── N:1 → Category (SuggestedCategory)
  ├── N:1 → User (AssignedStaff)
  ├── 1:N → Response
  └── 1:N → StatusHistory

Response
  ├── N:1 → Complaint
  └── N:1 → User (staff)

StatusHistory
  ├── N:1 → Complaint
  └── N:1 → User (ChangedBy)

Session
  └── N:1 → User
```

---

## Summary

The Python backend consists of 10 main files:

1. **main.py** - FastAPI app configuration and route registration
2. **database.py** - Database connection and helper functions
3. **auth.py** - Password hashing, session management, RBAC
4. **models.py** - Pydantic schemas for validation
5. **text_analysis.py** - Text analysis for categorization and similarity
6. **routes/auth.py** - Authentication endpoints
7. **routes/complaints.py** - Complaint CRUD endpoints
8. **routes/admin.py** - Admin management endpoints
9. **routes/analytics.py** - Analytics and reporting endpoints
10. **prisma/schema.prisma** - Database schema definition

All files work together to provide a secure, scalable backend for the University Feedback System.
