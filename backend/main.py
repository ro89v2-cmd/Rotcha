from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import List, Optional

from database import engine, get_db, Base
import models
import schemas
import crud

# Create tables
Base.metadata.create_all(bind=engine)

from config import SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES, ALLOWED_ORIGINS, DEBUG

app = FastAPI(
    title="Rotcha API",
    description="Tea & Coffee Ordering System API",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

# ==================== HELPER FUNCTIONS ====================
def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: int = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = crud.get_user(db, user_id=int(user_id))
    if user is None:
        raise credentials_exception
    return user

# ==================== AUTH ENDPOINTS ====================
@app.post("/auth/register", response_model=schemas.UserResponse, tags=["Auth"])
def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
    """Register new user"""
    db_user = crud.get_user_by_email(db, email=user.email)
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    db_user = crud.get_user_by_employee_id(db, employee_id=user.employee_id)
    if db_user:
        raise HTTPException(status_code=400, detail="Employee ID already registered")

    return crud.create_user(db=db, user=user)

@app.post("/auth/login", response_model=schemas.Token, tags=["Auth"])
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Login and get access token"""
    user = crud.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": str(user.id)})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user
    }

@app.get("/auth/me", response_model=schemas.UserResponse, tags=["Auth"])
def get_current_user_info(current_user: models.User = Depends(get_current_user)):
    """Get current user info"""
    return current_user

# ==================== CATEGORY ENDPOINTS ====================
@app.get("/categories", response_model=List[schemas.CategoryResponse], tags=["Categories"])
def get_categories(db: Session = Depends(get_db)):
    """Get all categories"""
    return crud.get_categories(db)

@app.post("/categories", response_model=schemas.CategoryResponse, tags=["Categories"])
def create_category(
    category: schemas.CategoryCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Create new category (Admin only)"""
    if current_user.role not in ["admin", "barista"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    return crud.create_category(db, category)

# ==================== PRODUCT ENDPOINTS ====================
@app.get("/products", response_model=List[schemas.ProductResponse], tags=["Products"])
def get_products(
    category_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Get all products"""
    return crud.get_products(db, category_id=category_id, skip=skip, limit=limit)

@app.get("/products/{product_id}", response_model=schemas.ProductResponse, tags=["Products"])
def get_product(product_id: int, db: Session = Depends(get_db)):
    """Get product by ID"""
    product = crud.get_product(db, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product

@app.post("/products", response_model=schemas.ProductResponse, tags=["Products"])
def create_product(
    product: schemas.ProductCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Create new product (Admin/Barista only)"""
    if current_user.role not in ["admin", "barista"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    return crud.create_product(db, product)

@app.put("/products/{product_id}", response_model=schemas.ProductResponse, tags=["Products"])
def update_product(
    product_id: int,
    product: schemas.ProductUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Update product (Admin/Barista only)"""
    if current_user.role not in ["admin", "barista"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    db_product = crud.update_product(db, product_id, product)
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")
    return db_product

@app.delete("/products/{product_id}", tags=["Products"])
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Delete product (Admin/Barista only)"""
    if current_user.role not in ["admin", "barista"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    product = crud.delete_product(db, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"message": "Product deleted successfully"}

# ==================== ORDER ENDPOINTS ====================
@app.get("/orders", response_model=List[schemas.OrderResponse], tags=["Orders"])
def get_orders(
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get orders - Employee sees own orders, Admin/Barista sees all"""
    if current_user.role in ["admin", "barista"]:
        return crud.get_orders(db, status=status, skip=skip, limit=limit)
    return crud.get_orders(db, user_id=current_user.id, status=status, skip=skip, limit=limit)

@app.get("/orders/{order_id}", response_model=schemas.OrderResponse, tags=["Orders"])
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get order by ID"""
    order = crud.get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if current_user.role == "employee" and order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    return order

@app.post("/orders", response_model=schemas.OrderResponse, tags=["Orders"])
def create_order(
    order: schemas.OrderCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Create new order"""
    db_order = crud.create_order(db, current_user.id, order)
    if not db_order:
        raise HTTPException(status_code=400, detail="Insufficient balance or credit")
    return db_order

@app.put("/orders/{order_id}/status", response_model=schemas.OrderResponse, tags=["Orders"])
def update_order_status(
    order_id: int,
    status_update: schemas.OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Update order status (Admin/Barista only)"""
    if current_user.role not in ["admin", "barista"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    order = crud.update_order_status(db, order_id, status_update.status)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

# ==================== WALLET ENDPOINTS ====================
@app.get("/wallet/transactions", response_model=List[schemas.TransactionResponse], tags=["Wallet"])
def get_transactions(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get user's transactions"""
    return crud.get_transactions(db, current_user.id, skip=skip, limit=limit)

@app.post("/wallet/topup", response_model=schemas.UserResponse, tags=["Wallet"])
def topup_wallet(
    topup: schemas.TopUpRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Top up wallet balance"""
    if topup.amount <= 0:
        raise HTTPException(status_code=400, detail="Invalid amount")
    user = crud.topup_wallet(db, current_user.id, topup.amount)
    return user

# ==================== INVENTORY ENDPOINTS ====================
@app.get("/inventory", response_model=List[schemas.InventoryResponse], tags=["Inventory"])
def get_inventory(
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get inventory items (Admin/Barista only)"""
    if current_user.role not in ["admin", "barista"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    return crud.get_inventory(db, category=category)

@app.get("/inventory/low-stock", response_model=List[schemas.InventoryResponse], tags=["Inventory"])
def get_low_stock(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get low stock items (Admin/Barista only)"""
    if current_user.role not in ["admin", "barista"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    return crud.get_low_stock_items(db)

@app.post("/inventory", response_model=schemas.InventoryResponse, tags=["Inventory"])
def create_inventory_item(
    item: schemas.InventoryCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Add new inventory item (Admin/Barista only)"""
    if current_user.role not in ["admin", "barista"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    return crud.create_inventory_item(db, item)

@app.put("/inventory/{item_id}", response_model=schemas.InventoryResponse, tags=["Inventory"])
def update_inventory_item(
    item_id: int,
    item: schemas.InventoryUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Update inventory item (Admin/Barista only)"""
    if current_user.role not in ["admin", "barista"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    db_item = crud.update_inventory(db, item_id, item)
    if not db_item:
        raise HTTPException(status_code=404, detail="Item not found")
    return db_item

# ==================== REPORTS ENDPOINTS ====================
@app.get("/reports/sales", tags=["Reports"])
def get_sales_report(
    days: int = 7,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get sales report (Admin only)"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized")
    results = crud.get_sales_report(db, days)
    return [
        {
            "date": str(r.date),
            "total_orders": r.total_orders,
            "total_revenue": float(r.total_revenue or 0)
        }
        for r in results
    ]

@app.get("/reports/popular-products", tags=["Reports"])
def get_popular_products(
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get popular products report (Admin only)"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized")
    results = crud.get_popular_products(db, limit)
    return [
        {
            "product_id": r.id,
            "product_name": r.name,
            "total_sold": int(r.total_sold or 0),
            "total_revenue": float(r.total_revenue or 0)
        }
        for r in results
    ]

@app.get("/reports/employee-spending", tags=["Reports"])
def get_employee_spending(
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get employee spending report (Admin only)"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized")
    results = crud.get_employee_spending(db, limit)
    return [
        {
            "user_id": r.id,
            "name": f"{r.first_name} {r.last_name}",
            "department": r.department,
            "total_orders": r.total_orders,
            "total_spent": float(r.total_spent or 0)
        }
        for r in results
    ]

# ==================== PROMO CODE ENDPOINTS ====================
@app.post("/promo/validate", tags=["Promo"])
def validate_promo_code(
    code: str,
    order_total: float,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Validate promo code and calculate discount"""
    promo = db.query(models.PromoCode).filter(
        models.PromoCode.code == code,
        models.PromoCode.is_active == True
    ).first()

    if not promo:
        raise HTTPException(status_code=404, detail="Invalid promo code")

    if promo.used_count >= promo.max_uses:
        raise HTTPException(status_code=400, detail="Promo code expired")

    if promo.expires_at and promo.expires_at < datetime.now():
        raise HTTPException(status_code=400, detail="Promo code expired")

    if order_total < promo.min_order:
        raise HTTPException(
            status_code=400,
            detail=f"Minimum order {promo.min_order} THB required"
        )

    if promo.discount_type == "percent":
        discount = order_total * (promo.discount_value / 100)
    else:
        discount = promo.discount_value

    return {
        "code": promo.code,
        "discount_type": promo.discount_type,
        "discount_value": promo.discount_value,
        "discount_amount": discount,
        "final_total": order_total - discount
    }

# ==================== SEED DATA ====================
@app.post("/seed", tags=["Admin"])
def seed_data(db: Session = Depends(get_db)):
    """Seed initial data for testing"""
    if not DEBUG:
        raise HTTPException(status_code=403, detail="Seed endpoint disabled in production")
    # Check if already seeded
    if db.query(models.Category).count() > 0:
        return {"message": "Data already seeded"}

    # Create categories
    categories = [
        {"name": "กาแฟ", "icon": "☕"},
        {"name": "ชา", "icon": "🍵"},
        {"name": "นม", "icon": "🥛"},
        {"name": "ปั่น", "icon": "🧊"},
    ]
    for cat in categories:
        db_cat = models.Category(**cat)
        db.add(db_cat)
    db.commit()

    # Create products
    products = [
        {"category_id": 1, "name": "อเมริกาโน่", "price": 45, "description": "เอสเปรสโซ่ผสมน้ำร้อน", "is_popular": True},
        {"category_id": 1, "name": "ลาเต้", "price": 55, "description": "เอสเปรสโซ่ผสมนมสด", "is_popular": True},
        {"category_id": 1, "name": "คาปูชิโน่", "price": 55, "description": "เอสเปรสโซ่ ฟองนม", "is_popular": False},
        {"category_id": 1, "name": "มอคค่า", "price": 60, "description": "เอสเปรสโซ่ ช็อกโกแลต นม", "is_popular": True},
        {"category_id": 2, "name": "ชาเขียว", "price": 45, "description": "ชาเขียวมัทฉะ", "is_popular": True},
        {"category_id": 2, "name": "ชาไทย", "price": 40, "description": "ชาไทยต้นตำรับ", "is_popular": True},
        {"category_id": 2, "name": "ชามะนาว", "price": 35, "description": "ชาผสมมะนาวสด", "is_popular": False},
        {"category_id": 3, "name": "นมสด", "price": 35, "description": "นมสดเย็น", "is_popular": False},
        {"category_id": 3, "name": "โกโก้", "price": 45, "description": "โกโก้ร้อน/เย็น", "is_popular": True},
        {"category_id": 4, "name": "กาแฟปั่น", "price": 65, "description": "กาแฟปั่นเย็น", "is_popular": True},
        {"category_id": 4, "name": "ชาเขียวปั่น", "price": 60, "description": "ชาเขียวปั่นเย็น", "is_popular": False},
    ]
    for prod in products:
        db_prod = models.Product(**prod)
        db.add(db_prod)
    db.commit()

    # Create admin user
    admin = models.User(
        employee_id="ADMIN001",
        email="admin@rotcha.com",
        password_hash=crud.pwd_context.hash("admin123"),
        first_name="Admin",
        last_name="Rotcha",
        phone="0800000000",
        department="IT",
        position="Administrator",
        role="admin",
        wallet_balance=10000
    )
    db.add(admin)

    # Create barista user
    barista = models.User(
        employee_id="BAR001",
        email="barista@rotcha.com",
        password_hash=crud.pwd_context.hash("barista123"),
        first_name="Barista",
        last_name="Rotcha",
        phone="0800000001",
        department="Cafe",
        position="Barista",
        role="barista",
        wallet_balance=5000
    )
    db.add(barista)

    # Create test employee
    employee = models.User(
        employee_id="EMP001",
        email="employee@rotcha.com",
        password_hash=crud.pwd_context.hash("employee123"),
        first_name="Test",
        last_name="Employee",
        phone="0800000002",
        department="Marketing",
        position="Staff",
        role="employee",
        wallet_balance=500
    )
    db.add(employee)
    db.commit()

    # Create inventory items
    inventory_items = [
        {"name": "เมล็ดกาแฟ Arabica", "category": "coffee", "quantity": 50, "unit": "kg", "min_quantity": 10},
        {"name": "เมล็ดกาแฟ Robusta", "category": "coffee", "quantity": 30, "unit": "kg", "min_quantity": 10},
        {"name": "นมสด", "category": "milk", "quantity": 100, "unit": "ลิตร", "min_quantity": 20},
        {"name": "นมข้นจืด", "category": "milk", "quantity": 50, "unit": "กระป๋อง", "min_quantity": 10},
        {"name": "ไซรัปวานิลลา", "category": "syrup", "quantity": 20, "unit": "ขวด", "min_quantity": 5},
        {"name": "ไซรัปคาราเมล", "category": "syrup", "quantity": 15, "unit": "ขวด", "min_quantity": 5},
        {"name": "วิปครีม", "category": "topping", "quantity": 30, "unit": "กระป๋อง", "min_quantity": 10},
        {"name": "ผงโกโก้", "category": "topping", "quantity": 25, "unit": "kg", "min_quantity": 5},
    ]
    for item in inventory_items:
        db_item = models.Inventory(**item)
        db.add(db_item)
    db.commit()

    # Create promo codes
    promo_codes = [
        {"code": "WELCOME10", "discount_type": "percent", "discount_value": 10, "max_uses": 100},
        {"code": "COFFEE20", "discount_type": "fixed", "discount_value": 20, "min_order": 100, "max_uses": 50},
    ]
    for promo in promo_codes:
        db_promo = models.PromoCode(**promo)
        db.add(db_promo)
    db.commit()

    return {"message": "Data seeded successfully"}

# ==================== ROOT ====================
@app.get("/", tags=["Root"])
def root():
    return {
        "message": "Welcome to Rotcha API",
        "docs": "/docs",
        "version": "1.0.0"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
