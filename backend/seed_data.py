from database import get_prisma
from auth import hash_password
from datetime import datetime, timedelta
import random

prisma = get_prisma()

async def main():
    # Connect to database
    await prisma.connect()
    
    # Clear existing data
    await prisma.statushistory.delete_many()
    await prisma.response.delete_many()
    await prisma.complaint.delete_many()
    await prisma.categorykeyword.delete_many()
    await prisma.category.delete_many()
    await prisma.user.delete_many()
    await prisma.department.delete_many()
    await prisma.session.delete_many()

    # Create Departments
    departments_data = [
        "IT/Internet",
        "Library",
        "Transport",
        "Cafeteria",
        "Hostel",
        "Academic Affairs",
        "Sports",
        "Administration"
    ]

    departments = []
    for dept_name in departments_data:
        dept = await prisma.department.create({"name": dept_name})
        departments.append(dept)

    # Create Users
    # Admin
    admin = await prisma.user.create({
        "email": "admin@university.edu",
        "password_hash": hash_password("admin123"),
        "role": "admin",
        "name": "System Administrator"
    })
    staff_users = []

    # Staff
    staff_data = [
        ("staff1@university.edu", "staff123", "John Doe", departments[0].id),
        ("staff2@university.edu", "staff123", "Alice Smith", departments[1].id),
        ("staff3@university.edu", "staff123", "Mike Johnson", departments[2].id),
    ]

    for email, password, name, dept_id in staff_data:
        staff = await prisma.user.create({
            "email": email,
            "password_hash": hash_password(password),
            "role": "staff",
            "name": name,
            "department_id": dept_id
        })
        staff_users.append(staff)

    # Students
    student_users = []
    for i in range(1, 21):
        student = await prisma.user.create({
            "email": f"student{i}@university.edu",
            "password_hash": hash_password("student123"),
            "role": "student",
            "name": f"Student {i}",
            "student_id": f"STU{20260000 + i}",
            "department_id": random.choice(departments).id
        })
        student_users.append(student)

    # Create Categories with Keywords
    categories_data = [
        {
            "name": "Infrastructure",
            "keywords": ["building", "classroom", "furniture", "maintenance", "repair", "broken", "leak", "electrical", "plumbing", "condition"]
        },
        {
            "name": "Service Quality",
            "keywords": ["staff", "behavior", "rude", "helpful", "service", "response", "delay", "slow", "efficient", "management"]
        },
        {
            "name": "Academic",
            "keywords": ["professor", "lecture", "exam", "grade", "syllabus", "course", "schedule", "assignment", "study", "material"]
        },
        {
            "name": "IT/Internet",
            "keywords": ["wifi", "internet", "computer", "lab", "software", "network", "connection", "slow", "access", "email"]
        },
        {
            "name": "Library",
            "keywords": ["book", "quiet", "space", "seating", "availability", "hours", "noise", "staff", "resource", "study"]
        },
        {
            "name": "Transport",
            "keywords": ["bus", "shuttle", "route", "timing", "schedule", "driver", "condition", "crowded", "late", "transport"]
        },
        {
            "name": "Cafeteria",
            "keywords": ["food", "quality", "price", "hygiene", "menu", "variety", "staff", "clean", "taste", "service"]
        },
        {
            "name": "Hostel",
            "keywords": ["room", "cleaning", "water", "electricity", "security", "warden", "maintenance", "noise", "mess", "facility"]
        }
    ]

    categories = []
    for cat_data in categories_data:
        category = await prisma.category.create({"name": cat_data["name"]})
        categories.append(category)
        
        for keyword in cat_data["keywords"]:
            await prisma.categorykeyword.create({
                "category_id": category.id,
                "keyword": keyword
            })

    # Create Complaints
    complaint_types = ["complaint", "suggestion", "feedback"]
    statuses = ["Submitted", "Under Review", "In Progress", "Resolved", "Rejected"]
    complaint_subjects = [
        "Poor internet connection in computer lab",
        "Broken furniture in classroom 302",
        "Rude behavior of library staff",
        "Cafeteria food quality needs improvement",
        "Bus shuttle always late in the morning",
        "Hostel room cleaning not done regularly",
        "Professor not covering syllabus properly",
        "Water pressure low in hostel bathrooms",
        "Library books not available on time",
        "WiFi not working in academic block",
        "Canteen prices are too high",
        "Study rooms in library always occupied",
        "Projector not working in lecture hall",
        "Maintenance request pending for weeks",
        "Air conditioning not working in lab",
        "Staff response time is very slow",
        "Need more seating in cafeteria",
        "Computer lab software outdated",
        "Hostel security needs improvement",
        "Campus lighting is insufficient at night"
    ]

    complaint_descriptions = [
        "The internet connection in the computer lab has been very slow for the past week. It's difficult to complete assignments and access online resources. Please fix this issue as soon as possible.",
        "Several desks and chairs in classroom 302 are broken. Students are unable to sit properly during lectures. This has been reported multiple times but no action has been taken.",
        "The library staff member at the help desk was extremely rude when I asked for assistance finding a book. This is not the first time such behavior has been observed.",
        "The quality of food in the cafeteria has declined significantly. The taste is inconsistent and the variety is limited. Prices have increased but quality has not improved.",
        "The morning shuttle bus from the hostel to academic block is consistently 15-20 minutes late. This causes students to miss early morning classes regularly.",
        "The hostel rooms are not being cleaned regularly as per schedule. Dust accumulates and common areas remain dirty. The cleaning staff needs to be more accountable.",
        "The professor for CS301 is not following the syllabus properly. Important topics are being skipped and students are concerned about exam preparation.",
        "The water pressure in hostel bathrooms has been very low for the past month. It's difficult to take showers and use the facilities properly.",
        "Books that are shown as available in the library catalog are often not found on the shelves. The system needs to be updated more frequently.",
        "WiFi connectivity in the academic block is very poor. Students cannot access the internet during lectures or in study areas. This affects academic work.",
        "The prices in the campus canteen have increased by 30% this semester. The quality and portion sizes have not improved accordingly. Students are struggling with the costs.",
        "The study rooms in the library are always occupied. There is no proper reservation system and students have to wait for hours to get a space.",
        "The projector in lecture hall B has not been working for two weeks. Professors have to use alternative methods which affects the quality of lectures.",
        "I submitted a maintenance request for my hostel room three weeks ago but no one has come to address the issue. The response time is unacceptable.",
        "The air conditioning in lab 3 is not working properly. It gets very hot in the afternoon making it difficult to concentrate on practical work.",
        "Staff response time to complaints and queries is very slow. Even urgent issues take several days to get a response, let alone resolution.",
        "The cafeteria needs more seating space especially during peak hours. Students often have to stand or eat outside which is inconvenient.",
        "The software in the computer lab is outdated. Many applications required for courses are not available or are old versions that don't work properly.",
        "Security in the hostel needs improvement. Outsiders are often seen entering without proper checks. This is a safety concern for residents.",
        "The campus lighting is insufficient at night especially in the pathways between academic block and hostel. This is a safety concern for students."
    ]

    # Generate about 300 complaints
    for i in range(1, 301):
        student = random.choice(student_users)
        subject = random.choice(complaint_subjects)
        description = random.choice(complaint_descriptions)
        dept = random.choice(departments)
        cat = random.choice(categories)
        status = random.choice(statuses)
        comp_type = random.choice(complaint_types)
        
        year = datetime.now().year
        count = i
        ref_number = f"CMP-{year}-{count:05d}"
        
        complaint = await prisma.complaint.create({
            "reference_number": ref_number,
            "student_id": student.id,
            "department_id": dept.id,
            "category_id": cat.id,
            "type": comp_type,
            "subject": subject,
            "description": description,
            "status": status,
            "assigned_staff_id": random.choice(staff_users).id if status in ["In Progress", "Resolved"] else None,
            "created_at": datetime.utcnow() - timedelta(days=random.randint(1, 60)),
            "resolved_at": datetime.utcnow() - timedelta(days=random.randint(1, 30)) if status == "Resolved" else None
        })
        
        # Add some responses for resolved complaints
        if status == "Resolved":
            await prisma.response.create({
                "complaint_id": complaint.id,
                "staff_id": random.choice(staff_users).id,
                "message": "Your complaint has been addressed. Thank you for your feedback."
            })
            
            await prisma.statushistory.create({
                "complaint_id": complaint.id,
                "old_status": "In Progress",
                "new_status": "Resolved",
                "changed_by": random.choice(staff_users).id
            })

    print("Seed data created successfully!")
    print(f"Created {len(departments)} departments")
    print(f"Created {len(student_users) + len(staff_users) + 1} users (1 admin, {len(staff_users)} staff, {len(student_users)} students)")
    print(f"Created {len(categories)} categories with keywords")
    print(f"Created 300 complaints")
    
    await prisma.disconnect()

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
