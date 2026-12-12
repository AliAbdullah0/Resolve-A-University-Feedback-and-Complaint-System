from fastapi import APIRouter, HTTPException, Depends
from database import get_prisma
from routes.auth import get_current_user
from auth import hash_password, check_role
from models import UserCreate, UserUpdate, UserResponse, DepartmentCreate, DepartmentUpdate, DepartmentResponse, CategoryCreate, CategoryUpdate, CategoryResponse, CategoryKeywordCreate, CategoryKeywordResponse

router = APIRouter()

# User management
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

# Department management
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

@router.post("/departments")
async def create_department(data: DepartmentCreate, current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    existing = await prisma.department.find_unique(where={"name": data.name})
    if existing:
        raise HTTPException(status_code=400, detail="Department already exists")
    
    department = await prisma.department.create({"name": data.name})
    
    return {"message": "Department created successfully", "department_id": department.id}

@router.put("/departments/{department_id}")
async def update_department(department_id: int, data: DepartmentUpdate, current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    department = await prisma.department.find_unique(where={"id": department_id})
    if not department:
        raise HTTPException(status_code=404, detail="Department not found")
    
    await prisma.department.update(where={"id": department_id}, data={"name": data.name})
    
    return {"message": "Department updated successfully"}

@router.delete("/departments/{department_id}")
async def delete_department(department_id: int, current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    department = await prisma.department.find_unique(where={"id": department_id})
    if not department:
        raise HTTPException(status_code=404, detail="Department not found")
    
    await prisma.department.delete(where={"id": department_id})
    
    return {"message": "Department deleted successfully"}

# Category management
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

@router.post("/categories")
async def create_category(data: CategoryCreate, current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    existing = await prisma.category.find_unique(where={"name": data.name})
    if existing:
        raise HTTPException(status_code=400, detail="Category already exists")
    
    category = await prisma.category.create({"name": data.name})
    
    return {"message": "Category created successfully", "category_id": category.id}

@router.put("/categories/{category_id}")
async def update_category(category_id: int, data: CategoryUpdate, current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    category = await prisma.category.find_unique(where={"id": category_id})
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    
    await prisma.category.update(where={"id": category_id}, data={"name": data.name})
    
    return {"message": "Category updated successfully"}

@router.delete("/categories/{category_id}")
async def delete_category(category_id: int, current_user = Depends(get_current_user)):
    if not check_role(current_user.role, ["admin"]):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    prisma = get_prisma()
    category = await prisma.category.find_unique(where={"id": category_id})
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    
    await prisma.category.delete(where={"id": category_id})
    
    return {"message": "Category deleted successfully"}

# Keyword management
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
