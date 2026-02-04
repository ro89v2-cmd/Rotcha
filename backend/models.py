from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base
import enum

class UserRole(str, enum.Enum):
    EMPLOYEE = "employee"
    ADMIN = "admin"
    BARISTA = "barista"

class OrderStatus(str, enum.Enum):
    PENDING = "pending"
    PREPARING = "preparing"
    READY = "ready"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

class TransactionType(str, enum.Enum):
    TOPUP = "topup"
    PAYMENT = "payment"
    REFUND = "refund"

# ==================== USERS ====================
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(String(20), unique=True, index=True)
    email = Column(String(100), unique=True, index=True)
    password_hash = Column(String(255))
    first_name = Column(String(50))
    last_name = Column(String(50))
    phone = Column(String(20))
    department = Column(String(50))
    position = Column(String(50))
    role = Column(String(20), default=UserRole.EMPLOYEE)
    wallet_balance = Column(Float, default=0.0)
    credit_limit = Column(Float, default=1000.0)
    credit_used = Column(Float, default=0.0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    orders = relationship("Order", back_populates="user")
    transactions = relationship("Transaction", back_populates="user")

# ==================== CATEGORIES ====================
class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True)
    icon = Column(String(10))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())

    products = relationship("Product", back_populates="category")

# ==================== PRODUCTS ====================
class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    category_id = Column(Integer, ForeignKey("categories.id"))
    name = Column(String(100))
    description = Column(Text)
    price = Column(Float)
    image_url = Column(String(255))
    is_available = Column(Boolean, default=True)
    is_popular = Column(Boolean, default=False)
    stock_quantity = Column(Integer, default=100)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    category = relationship("Category", back_populates="products")
    order_items = relationship("OrderItem", back_populates="product")

# ==================== ORDERS ====================
class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(20), unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    total_amount = Column(Float)
    discount_amount = Column(Float, default=0.0)
    final_amount = Column(Float)
    payment_method = Column(String(20))  # wallet, credit
    status = Column(String(20), default=OrderStatus.PENDING)
    note = Column(Text)
    promo_code = Column(String(20))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    completed_at = Column(DateTime)

    user = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order")

# ==================== ORDER ITEMS ====================
class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"))
    product_id = Column(Integer, ForeignKey("products.id"))
    quantity = Column(Integer, default=1)
    unit_price = Column(Float)
    customizations = Column(Text)  # JSON string for sweetness, milk, toppings
    subtotal = Column(Float)

    order = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="order_items")

# ==================== TRANSACTIONS ====================
class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    type = Column(String(20))  # topup, payment, refund
    amount = Column(Float)
    balance_after = Column(Float)
    description = Column(String(255))
    reference_id = Column(String(50))  # order_id or topup reference
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("User", back_populates="transactions")

# ==================== INVENTORY ====================
class Inventory(Base):
    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100))
    category = Column(String(50))  # coffee, milk, syrup, topping
    quantity = Column(Float)
    unit = Column(String(20))
    min_quantity = Column(Float, default=10)
    last_restocked = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

# ==================== PROMO CODES ====================
class PromoCode(Base):
    __tablename__ = "promo_codes"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(20), unique=True, index=True)
    discount_type = Column(String(20))  # percent, fixed
    discount_value = Column(Float)
    min_order = Column(Float, default=0)
    max_uses = Column(Integer, default=100)
    used_count = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    expires_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
