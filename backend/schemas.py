from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime

# ==================== USER SCHEMAS ====================
class UserCreate(BaseModel):
    employee_id: str
    email: str
    password: str
    first_name: str
    last_name: str
    phone: str
    department: str
    position: str

class UserLogin(BaseModel):
    email: str
    password: str

class UserResponse(BaseModel):
    id: int
    employee_id: str
    email: str
    first_name: str
    last_name: str
    phone: str
    department: str
    position: str
    role: str
    wallet_balance: float
    credit_limit: float
    credit_used: float
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True

class UserUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    department: Optional[str] = None
    position: Optional[str] = None

# ==================== CATEGORY SCHEMAS ====================
class CategoryCreate(BaseModel):
    name: str
    icon: str

class CategoryResponse(BaseModel):
    id: int
    name: str
    icon: str
    is_active: bool

    class Config:
        from_attributes = True

# ==================== PRODUCT SCHEMAS ====================
class ProductCreate(BaseModel):
    category_id: int
    name: str
    description: Optional[str] = None
    price: float
    image_url: Optional[str] = None
    is_available: bool = True
    is_popular: bool = False

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    image_url: Optional[str] = None
    is_available: Optional[bool] = None
    is_popular: Optional[bool] = None
    category_id: Optional[int] = None

class ProductResponse(BaseModel):
    id: int
    category_id: int
    name: str
    description: Optional[str]
    price: float
    image_url: Optional[str]
    is_available: bool
    is_popular: bool
    stock_quantity: int
    created_at: datetime

    class Config:
        from_attributes = True

# ==================== ORDER SCHEMAS ====================
class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int
    customizations: Optional[str] = None  # JSON string

class OrderCreate(BaseModel):
    items: List[OrderItemCreate]
    payment_method: str  # wallet, credit
    note: Optional[str] = None
    promo_code: Optional[str] = None

class OrderItemResponse(BaseModel):
    id: int
    product_id: int
    quantity: int
    unit_price: float
    customizations: Optional[str]
    subtotal: float

    class Config:
        from_attributes = True

class OrderResponse(BaseModel):
    id: int
    order_number: str
    user_id: int
    total_amount: float
    discount_amount: float
    final_amount: float
    payment_method: str
    status: str
    note: Optional[str]
    promo_code: Optional[str]
    created_at: datetime
    items: List[OrderItemResponse] = []

    class Config:
        from_attributes = True

class OrderStatusUpdate(BaseModel):
    status: str

# ==================== TRANSACTION SCHEMAS ====================
class TopUpRequest(BaseModel):
    amount: float

class TransactionResponse(BaseModel):
    id: int
    user_id: int
    type: str
    amount: float
    balance_after: float
    description: str
    reference_id: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True

# ==================== INVENTORY SCHEMAS ====================
class InventoryCreate(BaseModel):
    name: str
    category: str
    quantity: float
    unit: str
    min_quantity: float = 10

class InventoryUpdate(BaseModel):
    quantity: Optional[float] = None
    min_quantity: Optional[float] = None

class InventoryResponse(BaseModel):
    id: int
    name: str
    category: str
    quantity: float
    unit: str
    min_quantity: float
    last_restocked: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True

# ==================== PROMO CODE SCHEMAS ====================
class PromoCodeCreate(BaseModel):
    code: str
    discount_type: str  # percent, fixed
    discount_value: float
    min_order: float = 0
    max_uses: int = 100
    expires_at: Optional[datetime] = None

class PromoCodeResponse(BaseModel):
    id: int
    code: str
    discount_type: str
    discount_value: float
    min_order: float
    max_uses: int
    used_count: int
    is_active: bool
    expires_at: Optional[datetime]

    class Config:
        from_attributes = True

# ==================== AUTH SCHEMAS ====================
class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

class TokenData(BaseModel):
    user_id: Optional[int] = None

# ==================== REPORT SCHEMAS ====================
class SalesReport(BaseModel):
    date: str
    total_orders: int
    total_revenue: float
    average_order: float

class PopularProduct(BaseModel):
    product_id: int
    product_name: str
    total_sold: int
    total_revenue: float
