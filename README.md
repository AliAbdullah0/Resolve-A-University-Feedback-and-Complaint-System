# University Student Feedback, Complaint and Service Quality Management System

A web application for managing student feedback, complaints, and service quality within a university setting.

## Tech Stack

- **Backend**: Python, FastAPI, Uvicorn, Prisma ORM
- **Database**: SQLite with Prisma Client Python
- **Data Validation**: Pydantic
- **Analytics**: pandas
- **Frontend**: Next.js (App Router), Tailwind CSS, Recharts, Geist Sans

## Project Structure

```
project/
├── backend/
│   ├── main.py              # FastAPI app entry point
│   ├── database.py          # Prisma client setup
│   ├── auth.py              # Authentication functions
│   ├── models.py            # Pydantic schemas for validation
│   ├── text_analysis.py     # Text analysis utilities
│   ├── seed_data.py         # Sample data script
│   ├── requirements.txt     # Python dependencies
│   ├── prisma/              # Prisma schema and migrations
│   │   └── schema.prisma
│   ├── API_GUIDELINES.md    # API implementation guidelines
│   └── routes/              # API route modules
│       ├── auth.py
│       ├── complaints.py
│       ├── admin.py
│       └── analytics.py
├── frontend/                # Next.js application
│   ├── app/
│   │   ├── components/      # Reusable components
│   │   │   ├── TopNavbar.tsx
│   │   │   ├── LeftSidebar.tsx
│   │   │   ├── MainContent.tsx
│   │   │   └── Dashboard.tsx
│   │   ├── lib/             # API client
│   │   │   └── api.ts
│   │   ├── login/           # Login page
│   │   ├── student/         # Student pages
│   │   │   ├── submit/
│   │   │   └── my-complaints/
│   │   ├── staff/           # Staff pages
│   │   │   └── complaints/
│   │   └── admin/           # Admin pages
│   │       └── analytics/
│   └── package.json
├── assets/                  # Static assets
└── README.md                # This file
```

## How to Run

### Backend Setup

```bash
cd backend
pip install -r requirements.txt
python -m prisma generate  # Generate Prisma client
python seed_data.py       # Populate with sample data
uvicorn main:app --reload --port 8000
```

Backend API will be available at: `http://localhost:8000`
API Documentation: `http://localhost:8000/docs`

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Frontend will be available at: `http://localhost:3000`

## Demo Logins

The following demo accounts are available:

**Admin:**
- Email: admin@university.edu
- Password: admin123

**Staff:**
- Email: staff1@university.edu
- Password: staff123
- Email: staff2@university.edu
- Password: staff123
- Email: staff3@university.edu
- Password: staff123

**Students:**
- Email: student1@university.edu
- Password: student123
- (19 more student accounts available)

## Features

- **Student**: Submit complaints, track status, search history
- **Staff**: View/filter complaints, update status, assign, add responses
- **Admin**: Everything staff can do + manage users, departments, categories, view dashboard, export reports
- **Text Analysis**: Category suggestions, similar complaints, top terms
- **Analytics Dashboard**: Complaint statistics, charts, CSV export

## Backend Implementation

The backend structure is complete with placeholder files. Use `backend/API_GUIDELINES.md` as a reference to implement the API endpoints. The guideline document includes:

- All endpoint specifications
- Authentication middleware requirements
- Database query patterns
- Error handling guidelines
- Reference number generation logic
- Status flow management

## Frontend Pages

The frontend includes:

- **Login Page** (`/login`) - Dark-themed login form with demo credentials
- **Dashboard** (`/`) - Overview with stats cards and charts
- **Student Submit** (`/student/submit`) - Complaint submission form
- **Student My Complaints** (`/student/my-complaints`) - List and detail view
- **Staff Complaints** (`/staff/complaints`) - Filterable table with detail modal
- **Admin Analytics** (`/admin/analytics`) - Dashboard with Recharts

All pages use the application shell with top navbar and left sidebar (except login).
