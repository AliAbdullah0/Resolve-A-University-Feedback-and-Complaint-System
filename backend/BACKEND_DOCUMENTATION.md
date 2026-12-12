# University Feedback System - Backend Documentation

## Table of Contents
1. [Database Schema](#database-schema)
2. [Authentication Flow](#authentication-flow)
3. [API Endpoints](#api-endpoints)
4. [Text Analysis](#text-analysis)
5. [Project Structure](#project-structure)

---

## Database Schema

The application uses **Prisma ORM** with **SQLite** as the database. The schema is defined in `prisma/schema.prisma`.

### Entity Relationships

```
User (Student/Staff/Admin)
  ├── Student → Complaint[] (student_complaints)
  ├── Department (UserDepartment)
  ├── Session[]
  ├── AssignedStaff → Complaint[] (assigned_complaints)
  ├── Response[]
  └── StatusHistory[] (changed_by_user)

Department
  ├── User[] (UserDepartment)
  └── Complaint[]

Category
  ├── CategoryKeyword[]
  ├── Complaint[] (category_complaints)
  └── Complaint[] (suggested_complaints)

CategoryKeyword
  └── Category

Complaint
  ├── Student (User)
  ├── Department
  ├── Category (category_complaints)
  ├── Category (suggested_category)
  ├── AssignedStaff (User)
  ├── Response[]
  └── StatusHistory[]

Response
  ├── Complaint
  └── Staff (User)

StatusHistory
  ├── Complaint
  └── ChangedBy (User)

Session
  └── User
```

### Detailed Schema

#### User Model
```prisma
model User {
  id            Int         @id @default(autoincrement())
  email         String      @unique
  password_hash String
  role          String      // "student", "staff", "admin"
  student_id    String?     // Student ID from university system
  name          String?
  department_id Int?
  created_at    DateTime    @default(now())
  
  department            Department?      @relation("UserDepartment")
  assigned_complaints   Complaint[]
  responses             Response[]
  status_changes        StatusHistory[]
  student_complaints     Complaint[]
  sessions              Session[]
}
```

**Fields:**
- `id`: Primary key
- `email`: Unique email address for login
- `password_hash`: PBKDF2 hashed password (salted)
- `role`: User role - "student", "staff", or "admin"
- `student_id`: Optional university student ID
- `name`: Optional full name
- `department_id`: Optional department association

#### Department Model
```prisma
model Department {
  id         Int         @id @default(autoincrement())
  name       String      @unique
  
  users      User[]
  complaints Complaint[]
}
```

**Fields:**
- `id`: Primary key
- `name`: Unique department name (e.g., "Hostel", "Library", "Academic Affairs")

#### Category Model
```prisma
model Category {
  id          Int             @id @default(autoincrement())
  name        String          @unique
  
  keywords    CategoryKeyword[]
  category_complaints     Complaint[]
  suggested_complaints     Complaint[]
}
```

**Fields:**
- `id`: Primary key
- `name`: Unique category name (e.g., "Academic", "IT/Internet", "Infrastructure")

#### CategoryKeyword Model
```prisma
model CategoryKeyword {
  id         Int      @id @default(autoincrement())
  category_id Int
  keyword    String
  
  category   Category
  
  @@unique([category_id, keyword])
}
```

**Fields:**
- `id`: Primary key
- `category_id`: Foreign key to Category
- `keyword`: Keyword for category matching (e.g., "wifi", "network", "power")
- Unique constraint on (category_id, keyword)

#### Complaint Model
```prisma
model Complaint {
  id                   Int             @id @default(autoincrement())
  reference_number     String          @unique
  student_id           Int
  department_id        Int?
  category_id          Int?
  suggested_category_id Int?
  type                 String          // "complaint", "suggestion", "feedback"
  subject              String
  description          String
  status               String          @default("Submitted")
  assigned_staff_id    Int?
  created_at           DateTime        @default(now())
  resolved_at          DateTime?
  
  student              User
  department           Department?
  category             Category?
  suggested_category   Category?
  assigned_staff       User?
  responses            Response[]
  status_history       StatusHistory[]
}
```

**Fields:**
- `id`: Primary key
- `reference_number`: Auto-generated unique reference (e.g., "CMP-2026-00123")
- `student_id`: Foreign key to User (student who submitted)
- `department_id`: Optional department assignment
- `category_id`: Manual category assignment by staff
- `suggested_category_id`: Auto-suggested category based on text analysis
- `type`: Complaint type - "complaint", "suggestion", or "feedback"
- `subject`: Short subject line
- `description`: Detailed description
- `status`: Status workflow - "Submitted", "Under Review", "In Progress", "Resolved", "Rejected"
- `assigned_staff_id`: Staff member assigned to handle
- `created_at`: Submission timestamp
- `resolved_at`: Resolution timestamp

#### Response Model
```prisma
model Response {
  id           Int      @id @default(autoincrement())
  complaint_id Int
  staff_id     Int
  message      String
  created_at   DateTime @default(now())
  
  complaint    Complaint
  staff        User
}
```

**Fields:**
- `id`: Primary key
- `complaint_id`: Foreign key to Complaint
- `staff_id`: Foreign key to User (staff member)
- `message`: Response message content
- `created_at`: Response timestamp

#### StatusHistory Model
```prisma
model StatusHistory {
  id          Int      @id @default(autoincrement())
  complaint_id Int
  old_status  String?
  new_status  String
  changed_by  Int
  changed_at  DateTime @default(now())
  
  complaint   Complaint
  changed_by_user User
}
```

**Fields:**
- `id`: Primary key
- `complaint_id`: Foreign key to Complaint
- `old_status`: Previous status (null for initial status)
- `new_status`: New status
- `changed_by`: User ID who made the change
- `changed_at`: Timestamp of status change

#### Session Model
```prisma
model Session {
  id         Int      @id @default(autoincrement())
  user_id    Int
  token      String   @unique
  created_at DateTime @default(now())
  expires_at DateTime
  
  user       User
}
```

**Fields:**
- `id`: Primary key
- `user_id`: Foreign key to User
- `token`: Unique session token (URL-safe 32-byte random string)
- `created_at`: Session creation timestamp
- `expires_at`: Session expiration (24 hours from creation)

---

## Authentication Flow

### Password Hashing

The application uses **PBKDF2-HMAC-SHA256** for secure password hashing:

```python
# auth.py
SALT = b'university_feedback_salt'

def hash_password(password: str) -> str:
    pwd_bytes = password.encode('utf-8')
    hash_obj = hashlib.pbkdf2_hmac('sha256', pwd_bytes, SALT, 100000)
    return hash_obj.hex()

def verify_password(password: str, password_hash: str) -> bool:
    return hash_password(password) == password_hash
```

**Security Features:**
- 100,000 iterations for key derivation
- Salted hash prevents rainbow table attacks
- Constant salt (in production, use unique per-user salts)

### Session Management

#### Creating a Session
```python
async def create_session(user_id: int) -> str:
    prisma = get_prisma()
    token = secrets.token_urlsafe(32)  # 32-byte URL-safe random string
    expires_at = datetime.utcnow() + timedelta(hours=24)
    
    session = await prisma.session.create({
        "user_id": user_id,
        "token": token,
        "expires_at": expires_at
    })
    return token
```

#### Validating a Session
```python
async def get_user_by_token(token: str):
    prisma = get_prisma()
    session = await prisma.session.find_first(
        where={
            "token": token,
            "expires_at": {"gt": datetime.utcnow()}  # Not expired
        },
        include={"user": True}
    )
    
    if session:
        return session.user
    return None
```

#### Deleting a Session (Logout)
```python
async def delete_session(token: str):
    prisma = get_prisma()
    await prisma.session.delete_many(where={"token": token})
```

### Authentication Flow Diagram

```
1. LOGIN REQUEST
   ┌─────────────┐
   │  Frontend   │
   └──────┬──────┘
          │
          ↓ POST /api/auth/login
          │
   ┌─────────────────┐
   │  FastAPI Auth    │
   └──────┬──────────┘
          │
          ↓ Verify Credentials
   ┌─────────────────┐
   │  Database       │
   └──────┬──────────┘
          │
          ↓ User Found & Password Valid
          ↓ Create Session Token
   ┌─────────────────┐
   │  Return Token   │
   └──────┬──────────┘
          │
          ↓ Store in localStorage
   ┌─────────────┐
   │  Frontend   │
   └─────────────┘

2. SUBSEQUENT REQUESTS
   ┌─────────────┐
   │  Frontend   │
   └──────┬──────┘
          │
          ↓ Authorization: Bearer <token>
   ┌─────────────────┐
   │  FastAPI        │
   └──────┬──────────┘
          │
          ↓ get_current_user() Dependency
   ┌─────────────────┐
   │  Database       │
   └──────┬──────────┘
          │
          ↓ Validate Token & Expiry
          ↓ Return User Object
   ┌─────────────────┐
   │  Frontend   │
   └─────────────┘

3. LOGOUT
   ┌─────────────┐
   │  Frontend   │
   └──────┬──────┘
          │
          ↓ POST /api/auth/logout
   ┌─────────────────┐
   │  FastAPI        │
   └──────┬──────────┘
          │
          ↓ Delete Session from DB
   ┌─────────────────┝
   │  Frontend   │
   └──────┬──────┘
          │
          ↓ Clear localStorage
   ┌─────────────┐
   │  Frontend   │
   └─────────────┘
```

### Role-Based Access Control (RBAC)

```python
def check_role(user_role: str, allowed_roles: list) -> bool:
    return user_role in allowed_roles
```

**Role Permissions:**
- **admin**: Full access to all endpoints including user management
- **staff**: Access to complaints, analytics, departments, categories
- **student**: Can only submit and view their own complaints

---

## API Endpoints

### Base URL
```
http://localhost:8000/api
```

### Authentication Endpoints (`/api/auth`)

#### POST `/login`
Login with email and password.

**Request Body:**
```json
{
  "email": "student@university.edu",
  "password": "password123"
}
```

**Response:**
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

**Error Response (401):**
```json
{
  "detail": "Invalid email or password"
}
```

#### POST `/logout`
Logout and invalidate session.

**Headers:**
```
Authorization: Bearer <token>
```

**Response:**
```json
{
  "message": "Logged out successfully"
}
```

#### GET `/me`
Get current authenticated user information.

**Headers:**
```
Authorization: Bearer <token>
```

**Response:**
```json
{
  "id": 1,
  "email": "student@university.edu",
  "role": "student",
  "student_id": "STU001",
  "name": "John Doe",
  "department_id": null
}
```

---

### Complaints Endpoints (`/api/complaints`)

#### POST `/submit`
Submit a new complaint (requires authentication).

**Headers:**
```
Authorization: Bearer <token>
```

**Request Body:**
```json
{
  "type": "complaint",
  "subject": "Air conditioning not working",
  "description": "The AC unit in the computer lab is not cooling properly...",
  "department_id": 1,
  "student_id": "STU001"
}
```

**Response:**
```json
{
  "reference_number": "CMP-2026-00123",
  "message": "Complaint submitted successfully"
}
```

**Internal Process:**
1. Generates unique reference number (CMP-YYYY-#####)
2. Analyzes description to suggest category (using `suggest_categories()`)
3. Creates complaint with "Submitted" status
4. Stores suggested category for staff review

#### GET `/list`
List all complaints with filtering (staff/admin only).

**Headers:**
```
Authorization: Bearer <token>
```

**Query Parameters:**
- `department`: Filter by department ID
- `category`: Filter by category ID
- `status`: Filter by status
- `date_from`: Filter complaints after this date
- `date_to`: Filter complaints before this date
- `page`: Page number (default: 1)
- `limit`: Items per page (default: 10)

**Response:**
```json
{
  "complaints": [
    {
      "id": 1,
      "reference_number": "CMP-2026-00123",
      "student_id": 1,
      "department_id": 1,
      "category_id": 2,
      "suggested_category_id": 2,
      "type": "complaint",
      "subject": "Air conditioning not working",
      "description": "...",
      "status": "In Progress",
      "assigned_staff_id": 2,
      "created_at": "2026-12-01T10:00:00",
      "resolved_at": null,
      "is_overdue": false
    }
  ],
  "total": 50,
  "page": 1,
  "limit": 10
}
```

#### GET `/my`
Get current user's complaints (student only).

**Headers:**
```
Authorization: Bearer <token>
```

**Query Parameters:**
- `search`: Search by reference number or subject

**Response:**
```json
{
  "complaints": [
    {
      "id": 1,
      "reference_number": "CMP-2026-00123",
      "subject": "Air conditioning not working",
      "status": "In Progress",
      "is_overdue": false,
      ...
    }
  ]
}
```

#### GET `/{complaint_id}`
Get complaint details with responses and status history.

**Headers:**
```
Authorization: Bearer <token>
```

**Response:**
```json
{
  "complaint": {
    "id": 1,
    "reference_number": "CMP-2026-00123",
    "subject": "Air conditioning not working",
    "description": "...",
    "status": "In Progress",
    ...
  },
  "responses": [
    {
      "id": 1,
      "complaint_id": 1,
      "staff_id": 2,
      "message": "Technician visit scheduled for tomorrow",
      "created_at": "2026-12-02T14:30:00"
    }
  ],
  "status_history": [
    {
      "id": 1,
      "complaint_id": 1,
      "old_status": null,
      "new_status": "Submitted",
      "changed_by": 1,
      "changed_at": "2026-12-01T10:00:00"
    },
    {
      "id": 2,
      "complaint_id": 1,
      "old_status": "Submitted",
      "new_status": "In Progress",
      "changed_by": 2,
      "changed_at": "2026-12-02T09:00:00"
    }
  ]
}
```

#### PUT `/{complaint_id}`
Update complaint (staff/admin only).

**Headers:**
```
Authorization: Bearer <token>
```

**Request Body:**
```json
{
  "status": "Resolved",
  "assigned_staff_id": 3,
  "category_id": 2
}
```

**Response:**
```json
{
  "message": "Complaint updated successfully"
}
```

**Internal Process:**
1. Updates complaint fields
2. If status changed, records in StatusHistory
3. If status is "Resolved", sets `resolved_at` timestamp

#### POST `/{complaint_id}/response`
Add a response to a complaint (staff/admin only).

**Headers:**
```
Authorization: Bearer <token>
```

**Request Body:**
```json
{
  "message": "Technician visit scheduled for tomorrow"
}
```

**Response:**
```json
{
  "message": "Response added successfully"
}
```

#### GET `/{complaint_id}/similar`
Find similar complaints using text analysis (staff/admin only).

**Headers:**
```
Authorization: Bearer <token>
```

**Response:**
```json
{
  "similar_complaints": [
    {
      "complaint_id": 5,
      "reference_number": "CMP-2026-00089",
      "subject": "AC not cooling in lab",
      "score": 0.45,
      "shared_words": ["ac", "cooling", "lab"]
    }
  ]
}
```

---

### Admin Endpoints (`/api/admin`)

#### User Management

##### GET `/users`
List all users (admin only).

**Response:**
```json
{
  "users": [
    {
      "id": 1,
      "email": "student@university.edu",
      "role": "student",
      "student_id": "STU001",
      "name": "John Doe",
      "department_id": null
    }
  ]
}
```

##### POST `/users`
Create a new user (admin only).

**Request Body:**
```json
{
  "email": "new.staff@university.edu",
  "password": "securepass123",
  "role": "staff",
  "student_id": "STU002",
  "name": "Jane Smith",
  "department_id": 1
}
```

**Response:**
```json
{
  "message": "User created successfully",
  "user_id": 2
}
```

##### PUT `/users/{user_id}`
Update a user (admin only).

##### DELETE `/users/{user_id}`
Delete a user (admin only).

#### Department Management

##### GET `/departments`
List all departments (all authenticated users).

**Response:**
```json
{
  "departments": [
    {"id": 1, "name": "Hostel"},
    {"id": 2, "name": "Library"},
    {"id": 3, "name": "Academic Affairs"}
  ]
}
```

##### POST `/departments`
Create a department (admin only).

##### PUT `/departments/{department_id}`
Update a department (admin only).

##### DELETE `/departments/{department_id}`
Delete a department (admin only).

#### Category Management

##### GET `/categories`
List all categories (staff/admin).

**Response:**
```json
{
  "categories": [
    {"id": 1, "name": "Academic"},
    {"id": 2, "name": "IT/Internet"},
    {"id": 3, "name": "Infrastructure"}
  ]
}
```

##### POST `/categories`
Create a category (admin only).

##### PUT `/categories/{category_id}`
Update a category (admin only).

##### DELETE `/categories/{category_id}`
Delete a category (admin only).

#### Keyword Management

##### GET `/categories/{category_id}/keywords`
Get keywords for a category (staff/admin).

**Response:**
```json
{
  "keywords": [
    {"id": 1, "category_id": 2, "keyword": "wifi"},
    {"id": 2, "category_id": 2, "keyword": "network"}
  ]
}
```

##### POST `/categories/{category_id}/keywords`
Add a keyword to a category (admin only).

##### DELETE `/keywords/{keyword_id}`
Delete a keyword (admin only).

---

### Analytics Endpoints (`/api/analytics`)

#### GET `/stats`
Get complaint statistics (staff/admin only).

**Query Parameters:**
- `department`: Filter by department
- `category`: Filter by category
- `date_from`: Start date filter
- `date_to`: End date filter

**Response:**
```json
{
  "total": 150,
  "resolved": 65,
  "unresolved": 85,
  "pending": 45,
  "overdue": 12
}
```

#### GET `/departments`
Get complaint count by department (staff/admin only).

**Response:**
```json
{
  "departments": [
    {"department_id": 1, "department_name": "Hostel", "count": 45},
    {"department_id": 2, "department_name": "Library", "count": 32},
    {"department_id": 3, "department_name": "Academic Affairs", "count": 28}
  ]
}
```

#### GET `/categories`
Get complaint count by category (staff/admin only).

**Response:**
```json
{
  "categories": [
    {"category_id": 1, "category_name": "Academic", "count": 38},
    {"category_id": 2, "category_name": "IT/Internet", "count": 35},
    {"category_id": 3, "category_name": "Infrastructure", "count": 28}
  ]
}
```

#### GET `/top-terms`
Get most frequently reported terms (staff/admin only).

**Query Parameters:**
- `n`: Number of terms to return (default: 10)

**Response:**
```json
{
  "terms": [
    {"term": "wifi", "count": 25},
    {"term": "ac", "count": 18},
    {"term": "network", "count": 15}
  ]
}
```

#### GET `/top-phrases`
Get most repeated 2-word phrases (staff/admin only).

#### GET `/timeline`
Get received vs resolved over time (staff/admin only).

**Query Parameters:**
- `period`: "daily", "weekly", or "monthly" (default: "daily")

**Response:**
```json
{
  "timeline": [
    {"date": "2026-12-01", "received": 15, "resolved": 8},
    {"date": "2026-12-02", "received": 12, "resolved": 10},
    {"date": "2026-12-03", "received": 18, "resolved": 15}
  ]
}
```

#### GET `/avg-resolution-time`
Get average resolution time in days (staff/admin only).

**Response:**
```json
{
  "avg_days": 4.5
}
```

#### GET `/export`
Export complaints as CSV (staff/admin only).

**Response:**
- Content-Type: `text/csv`
- Content-Disposition: `attachment; filename=complaints_export.csv`

---

## Text Analysis

The `text_analysis.py` module provides intelligent categorization and similarity detection.

### Text Cleaning

```python
def clean_text(text: str) -> List[str]:
    """Clean text: lowercase, remove punctuation, remove stop words."""
    text = text.lower()
    text = re.sub(r'[^\w\s]', ' ', text)
    words = text.split()
    words = [word for word in words if word not in STOP_WORDS and len(word) > 2]
    return words
```

**Process:**
1. Convert to lowercase
2. Remove punctuation
3. Split into words
4. Remove stop words (the, a, an, is, are, etc.)
5. Filter words shorter than 3 characters

### Category Suggestion

```python
async def suggest_categories(text: str) -> List[Dict]:
    """Suggest categories based on keyword matching."""
    words = set(clean_text(text))
    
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

**Example:**
- Input: "The wifi in the lab keeps dropping"
- Cleaned words: ["wifi", "lab", "keeps", "dropping"]
- Keywords for "IT/Internet": ["wifi", "network", "internet", "connection"]
- Match: ["wifi"] → Suggests "IT/Internet" category

### Similar Complaint Detection (Jaccard Similarity)

```python
async def find_similar(complaint_id: int, threshold: float = 0.3) -> List[Dict]:
    """Find similar complaints using Jaccard similarity."""
    target = await prisma.complaint.find_unique(where={"id": complaint_id})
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

**Similarity Score:**
- 0.0: No similarity
- 0.3: Threshold for considering similar
- 1.0: Identical descriptions

---

## Project Structure

```
backend/
├── main.py              # FastAPI application entry point
├── database.py           # Database connection and helpers
├── auth.py              # Authentication functions (hashing, sessions)
├── models.py             # Pydantic schemas for API validation
├── text_analysis.py      # Text analysis and categorization
├── routes/               # API route modules
│   ├── auth.py          # Authentication endpoints
│   ├── complaints.py    # Complaint CRUD endpoints
│   ├── admin.py         # Admin management endpoints
│   └── analytics.py     # Analytics endpoints
├── prisma/
│   ├── schema.prisma     # Prisma schema definition
│   └── feedback_system.db # SQLite database file
├── requirements.txt       # Python dependencies
├── .env                  # Environment variables (DATABASE_URL)
└── seed_data.py         # Database seeding script
```

### Dependencies (requirements.txt)

```
fastapi
uvicorn
prisma
python-dotenv
```

### Environment Variables (.env)

```
DATABASE_URL="file:./prisma/feedback_system.db"
```

---

## Running the Backend

### Installation
```bash
cd backend
pip install -r requirements.txt
```

### Database Setup
```bash
npx prisma generate
npx prisma db push
python seed_data.py  # Optional: seed with sample data
```

### Running the Server
```bash
uvicorn main:app --reload
```

Server runs at: `http://localhost:8000`

API documentation: `http://localhost:8000/docs`

---

## Security Considerations

1. **Password Hashing**: PBKDF2 with 100,000 iterations
2. **Session Tokens**: URL-safe random 32-byte strings
3. **Session Expiration**: 24-hour expiry
4. **Role-Based Access**: Staff and admin-only endpoints protected
5. **CORS**: Configured for frontend at `http://localhost:3000`
6. **SQL Injection**: Protected by Prisma ORM parameterized queries
7. **XSS**: Input validation through Pydantic schemas

---

## Overdue Detection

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
        return delta.days > 7  # Overdue after 7 days
    return False
```

A complaint is considered overdue if:
- Status is NOT "Resolved" or "Rejected"
- Has no resolution date
- Created more than 7 days ago

---

## Reference Number Generation

```python
async def generate_reference_number():
    prisma = get_prisma()
    year = datetime.now().year
    count = await prisma complaint.count(
        where={
            "reference_number": {"startswith": f"CMP-{year}-"}
        }
    )
    return f"CMP-{year}-{count + 1:05d}"
```

Format: `CMP-YYYY-#####` (e.g., CMP-2026-00123)

---

## Status Workflow

```
Submitted → Under Review → In Progress → Resolved
              ↓
            Rejected
```

Each status change is recorded in the `StatusHistory` table with:
- Previous status
- New status
- User who made the change
- Timestamp
