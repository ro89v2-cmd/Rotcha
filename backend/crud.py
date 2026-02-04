from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from datetime import datetime, timedelta
import random
import string
from passlib.context import CryptContext

import models
import schemas

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def generate_order_number():
    """Generate unique order number like RC-240203-001"""
    date_part = datetime.now().strftime("%y%m%d")
    random_part = ''.join(random.choices(string.digits, k=3))
    return f"RC-{date_part}-{random_part}"

# ==================== USER CRUD ====================
def get_user(db: Session, user_id: int):
    return db.query(models.User).filter(models.User.id == user_id).first()

def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()

def get_user_by_employee_id(db: Session, employee_id: str):
    return db.query(models.User).filter(models.User.employee_id == employee_id).first()

def get_users(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.User).offset(skip).limit(limit).all()

def create_user(db: Session, user: schemas.UserCreate):
    hashed_password = pwd_context.hash(user.password)
    db_user = models.User(
        employee_id=user.employee_id,
        email=user.email,
        password_hash=hashed_password,
        first_name=user.first_name,
        last_name=user.last_name,
        phone=user.phone,
        department=user.department,
        position=user.position
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def verify_password(plain_password: str, hashed_password: str):
    return pwd_context.verify(plain_password, hashed_password)

def authenticate_user(db: Session, email: str, password: str):
    user = get_user_by_email(db, email)
    if not user:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user

# ==================== CATEGORY CRUD ====================
def get_categories(db: Session):
    return db.query(models.Category).filter(models.Category.is_active == True).all()

def create_category(db: Session, category: schemas.CategoryCreate):
    db_category = models.Category(**category.model_dump())
    db.add(db_category)
    db.commit()
    db.refresh(db_category)
    return db_category

# ==================== PRODUCT CRUD ====================
def get_products(db: Session, category_id: int = None, skip: int = 0, limit: int = 100):
    query = db.query(models.Product)
    if category_id:
        query = query.filter(models.Product.category_id == category_id)
    return query.offset(skip).limit(limit).all()

def get_product(db: Session, product_id: int):
    return db.query(models.Product).filter(models.Product.id == product_id).first()

def create_product(db: Session, product: schemas.ProductCreate):
    db_product = models.Product(**product.model_dump())
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return db_product

def update_product(db: Session, product_id: int, product: schemas.ProductUpdate):
    db_product = get_product(db, product_id)
    if db_product:
        update_data = product.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_product, key, value)
        db.commit()
        db.refresh(db_product)
    return db_product

def delete_product(db: Session, product_id: int):
    db_product = get_product(db, product_id)
    if db_product:
        db.delete(db_product)
        db.commit()
    return db_product

# ==================== ORDER CRUD ====================
def get_orders(db: Session, user_id: int = None, status: str = None, skip: int = 0, limit: int = 100):
    query = db.query(models.Order)
    if user_id:
        query = query.filter(models.Order.user_id == user_id)
    if status:
        query = query.filter(models.Order.status == status)
    return query.order_by(desc(models.Order.created_at)).offset(skip).limit(limit).all()

def get_order(db: Session, order_id: int):
    return db.query(models.Order).filter(models.Order.id == order_id).first()

def create_order(db: Session, user_id: int, order: schemas.OrderCreate):
    # Calculate totals
    total_amount = 0
    order_items = []

    for item in order.items:
        product = get_product(db, item.product_id)
        if not product:
            continue
        subtotal = product.price * item.quantity
        total_amount += subtotal
        order_items.append({
            "product_id": item.product_id,
            "quantity": item.quantity,
            "unit_price": product.price,
            "customizations": item.customizations,
            "subtotal": subtotal
        })

    # Apply promo code discount
    discount_amount = 0
    if order.promo_code:
        promo = db.query(models.PromoCode).filter(
            models.PromoCode.code == order.promo_code,
            models.PromoCode.is_active == True
        ).first()
        if promo and promo.used_count < promo.max_uses:
            if promo.discount_type == "percent":
                discount_amount = total_amount * (promo.discount_value / 100)
            else:
                discount_amount = promo.discount_value
            promo.used_count += 1

    final_amount = total_amount - discount_amount

    # Check payment method and balance
    user = get_user(db, user_id)
    if order.payment_method == "wallet":
        if user.wallet_balance < final_amount:
            return None  # Insufficient balance
        user.wallet_balance -= final_amount
    elif order.payment_method == "credit":
        available_credit = user.credit_limit - user.credit_used
        if available_credit < final_amount:
            return None  # Insufficient credit
        user.credit_used += final_amount

    # Create order
    db_order = models.Order(
        order_number=generate_order_number(),
        user_id=user_id,
        total_amount=total_amount,
        discount_amount=discount_amount,
        final_amount=final_amount,
        payment_method=order.payment_method,
        note=order.note,
        promo_code=order.promo_code
    )
    db.add(db_order)
    db.commit()
    db.refresh(db_order)

    # Create order items
    for item_data in order_items:
        db_item = models.OrderItem(order_id=db_order.id, **item_data)
        db.add(db_item)

    # Create transaction
    create_transaction(
        db, user_id, "payment", final_amount,
        f"Order {db_order.order_number}", str(db_order.id)
    )

    db.commit()
    db.refresh(db_order)
    return db_order

def update_order_status(db: Session, order_id: int, status: str):
    db_order = get_order(db, order_id)
    if db_order:
        db_order.status = status
        if status == "completed":
            db_order.completed_at = datetime.now()
        db.commit()
        db.refresh(db_order)
    return db_order

# ==================== TRANSACTION CRUD ====================
def get_transactions(db: Session, user_id: int, skip: int = 0, limit: int = 50):
    return db.query(models.Transaction).filter(
        models.Transaction.user_id == user_id
    ).order_by(desc(models.Transaction.created_at)).offset(skip).limit(limit).all()

def create_transaction(db: Session, user_id: int, trans_type: str, amount: float, description: str, reference_id: str = None):
    user = get_user(db, user_id)
    balance_after = user.wallet_balance

    db_transaction = models.Transaction(
        user_id=user_id,
        type=trans_type,
        amount=amount,
        balance_after=balance_after,
        description=description,
        reference_id=reference_id
    )
    db.add(db_transaction)
    db.commit()
    db.refresh(db_transaction)
    return db_transaction

def topup_wallet(db: Session, user_id: int, amount: float):
    user = get_user(db, user_id)
    if user:
        user.wallet_balance += amount
        db.commit()
        db.refresh(user)
        create_transaction(db, user_id, "topup", amount, f"Top up {amount:.2f} THB")
    return user

# ==================== INVENTORY CRUD ====================
def get_inventory(db: Session, category: str = None):
    query = db.query(models.Inventory)
    if category:
        query = query.filter(models.Inventory.category == category)
    return query.all()

def get_inventory_item(db: Session, item_id: int):
    return db.query(models.Inventory).filter(models.Inventory.id == item_id).first()

def create_inventory_item(db: Session, item: schemas.InventoryCreate):
    db_item = models.Inventory(**item.model_dump())
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item

def update_inventory(db: Session, item_id: int, item: schemas.InventoryUpdate):
    db_item = get_inventory_item(db, item_id)
    if db_item:
        update_data = item.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_item, key, value)
        if "quantity" in update_data:
            db_item.last_restocked = datetime.now()
        db.commit()
        db.refresh(db_item)
    return db_item

def get_low_stock_items(db: Session):
    return db.query(models.Inventory).filter(
        models.Inventory.quantity <= models.Inventory.min_quantity
    ).all()

# ==================== REPORTS ====================
def get_sales_report(db: Session, days: int = 7):
    start_date = datetime.now() - timedelta(days=days)
    results = db.query(
        func.date(models.Order.created_at).label('date'),
        func.count(models.Order.id).label('total_orders'),
        func.sum(models.Order.final_amount).label('total_revenue')
    ).filter(
        models.Order.created_at >= start_date,
        models.Order.status != "cancelled"
    ).group_by(
        func.date(models.Order.created_at)
    ).all()

    return results

def get_popular_products(db: Session, limit: int = 10):
    results = db.query(
        models.Product.id,
        models.Product.name,
        func.sum(models.OrderItem.quantity).label('total_sold'),
        func.sum(models.OrderItem.subtotal).label('total_revenue')
    ).join(
        models.OrderItem, models.Product.id == models.OrderItem.product_id
    ).group_by(
        models.Product.id
    ).order_by(
        desc('total_sold')
    ).limit(limit).all()

    return results

def get_employee_spending(db: Session, limit: int = 20):
    results = db.query(
        models.User.id,
        models.User.first_name,
        models.User.last_name,
        models.User.department,
        func.count(models.Order.id).label('total_orders'),
        func.sum(models.Order.final_amount).label('total_spent')
    ).join(
        models.Order, models.User.id == models.Order.user_id
    ).filter(
        models.Order.status != "cancelled"
    ).group_by(
        models.User.id
    ).order_by(
        desc('total_spent')
    ).limit(limit).all()

    return results
