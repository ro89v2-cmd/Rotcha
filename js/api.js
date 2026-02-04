/**
 * Rotcha API Service
 * JavaScript service for connecting frontend to FastAPI backend
 */

const API_BASE_URL = window.ROTCHA_API_URL || '';

// ==================== TOKEN MANAGEMENT ====================
const TokenService = {
    getToken() {
        return localStorage.getItem('rotcha_token');
    },

    setToken(token) {
        localStorage.setItem('rotcha_token', token);
    },

    removeToken() {
        localStorage.removeItem('rotcha_token');
    },

    getUser() {
        const user = localStorage.getItem('rotcha_user');
        return user ? JSON.parse(user) : null;
    },

    setUser(user) {
        localStorage.setItem('rotcha_user', JSON.stringify(user));
    },

    removeUser() {
        localStorage.removeItem('rotcha_user');
    },

    isLoggedIn() {
        return !!this.getToken();
    },

    logout() {
        this.removeToken();
        this.removeUser();
        window.location.href = 'login.html';
    }
};

// ==================== API REQUEST HELPER ====================
async function apiRequest(endpoint, options = {}) {
    const url = `${API_BASE_URL}${endpoint}`;
    const token = TokenService.getToken();

    const defaultHeaders = {
        'Content-Type': 'application/json',
    };

    if (token) {
        defaultHeaders['Authorization'] = `Bearer ${token}`;
    }

    const config = {
        ...options,
        headers: {
            ...defaultHeaders,
            ...options.headers,
        },
    };

    try {
        const response = await fetch(url, config);

        if (response.status === 401) {
            TokenService.logout();
            throw new Error('Session expired. Please login again.');
        }

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || 'API request failed');
        }

        return data;
    } catch (error) {
        console.error('API Error:', error);
        throw error;
    }
}

// ==================== AUTH API ====================
const AuthAPI = {
    async register(userData) {
        return apiRequest('/auth/register', {
            method: 'POST',
            body: JSON.stringify(userData),
        });
    },

    async login(email, password) {
        const formData = new URLSearchParams();
        formData.append('username', email);
        formData.append('password', password);

        const response = await fetch(`${API_BASE_URL}/auth/login`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
            },
            body: formData,
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || 'Login failed');
        }

        TokenService.setToken(data.access_token);
        TokenService.setUser(data.user);

        return data;
    },

    async getCurrentUser() {
        return apiRequest('/auth/me');
    },

    logout() {
        TokenService.logout();
    }
};

// ==================== CATEGORIES API ====================
const CategoriesAPI = {
    async getAll() {
        return apiRequest('/categories');
    },

    async create(categoryData) {
        return apiRequest('/categories', {
            method: 'POST',
            body: JSON.stringify(categoryData),
        });
    }
};

// ==================== PRODUCTS API ====================
const ProductsAPI = {
    async getAll(categoryId = null) {
        const params = categoryId ? `?category_id=${categoryId}` : '';
        return apiRequest(`/products${params}`);
    },

    async getById(productId) {
        return apiRequest(`/products/${productId}`);
    },

    async create(productData) {
        return apiRequest('/products', {
            method: 'POST',
            body: JSON.stringify(productData),
        });
    },

    async update(productId, productData) {
        return apiRequest(`/products/${productId}`, {
            method: 'PUT',
            body: JSON.stringify(productData),
        });
    },

    async delete(productId) {
        return apiRequest(`/products/${productId}`, {
            method: 'DELETE',
        });
    }
};

// ==================== ORDERS API ====================
const OrdersAPI = {
    async getAll(status = null) {
        const params = status ? `?status=${status}` : '';
        return apiRequest(`/orders${params}`);
    },

    async getById(orderId) {
        return apiRequest(`/orders/${orderId}`);
    },

    async create(orderData) {
        return apiRequest('/orders', {
            method: 'POST',
            body: JSON.stringify(orderData),
        });
    },

    async updateStatus(orderId, status) {
        return apiRequest(`/orders/${orderId}/status`, {
            method: 'PUT',
            body: JSON.stringify({ status }),
        });
    }
};

// ==================== WALLET API ====================
const WalletAPI = {
    async getTransactions() {
        return apiRequest('/wallet/transactions');
    },

    async topUp(amount) {
        return apiRequest('/wallet/topup', {
            method: 'POST',
            body: JSON.stringify({ amount }),
        });
    }
};

// ==================== INVENTORY API ====================
const InventoryAPI = {
    async getAll(category = null) {
        const params = category ? `?category=${category}` : '';
        return apiRequest(`/inventory${params}`);
    },

    async getLowStock() {
        return apiRequest('/inventory/low-stock');
    },

    async create(itemData) {
        return apiRequest('/inventory', {
            method: 'POST',
            body: JSON.stringify(itemData),
        });
    },

    async update(itemId, itemData) {
        return apiRequest(`/inventory/${itemId}`, {
            method: 'PUT',
            body: JSON.stringify(itemData),
        });
    }
};

// ==================== REPORTS API ====================
const ReportsAPI = {
    async getSales(days = 7) {
        return apiRequest(`/reports/sales?days=${days}`);
    },

    async getPopularProducts(limit = 10) {
        return apiRequest(`/reports/popular-products?limit=${limit}`);
    },

    async getEmployeeSpending(limit = 20) {
        return apiRequest(`/reports/employee-spending?limit=${limit}`);
    }
};

// ==================== PROMO API ====================
const PromoAPI = {
    async validate(code, orderTotal) {
        return apiRequest(`/promo/validate?code=${code}&order_total=${orderTotal}`);
    }
};

// ==================== SEED DATA ====================
async function seedData() {
    return apiRequest('/seed', { method: 'POST' });
}

// ==================== CART MANAGEMENT (Local Storage) ====================
const CartService = {
    getCart() {
        const cart = localStorage.getItem('rotcha_cart');
        return cart ? JSON.parse(cart) : [];
    },

    setCart(cart) {
        localStorage.setItem('rotcha_cart', JSON.stringify(cart));
    },

    addItem(product, quantity = 1, customizations = {}) {
        const cart = this.getCart();
        const existingIndex = cart.findIndex(
            item => item.product_id === product.id &&
                    JSON.stringify(item.customizations) === JSON.stringify(customizations)
        );

        if (existingIndex > -1) {
            cart[existingIndex].quantity += quantity;
        } else {
            cart.push({
                id: product.id,
                product_id: product.id,
                name: product.name,
                price: product.price,
                quantity,
                customizations
            });
        }

        this.setCart(cart);
        this.updateCartBadge();
        return cart;
    },

    removeItem(index) {
        const cart = this.getCart();
        cart.splice(index, 1);
        this.setCart(cart);
        this.updateCartBadge();
        return cart;
    },

    updateQuantity(index, quantity) {
        const cart = this.getCart();
        if (quantity <= 0) {
            return this.removeItem(index);
        }
        cart[index].quantity = quantity;
        this.setCart(cart);
        return cart;
    },

    clearCart() {
        localStorage.removeItem('rotcha_cart');
        this.updateCartBadge();
    },

    getTotal() {
        const cart = this.getCart();
        return cart.reduce((total, item) => total + (item.price * item.quantity), 0);
    },

    getItemCount() {
        const cart = this.getCart();
        return cart.reduce((count, item) => count + item.quantity, 0);
    },

    updateCartBadge() {
        const badge = document.getElementById('cart-badge');
        if (badge) {
            const count = this.getItemCount();
            badge.textContent = count;
            badge.style.display = count > 0 ? 'flex' : 'none';
        }
    }
};

// ==================== UI HELPERS ====================
const UIHelpers = {
    showLoading() {
        const loader = document.getElementById('loading');
        if (loader) loader.classList.remove('hidden');
    },

    hideLoading() {
        const loader = document.getElementById('loading');
        if (loader) loader.classList.add('hidden');
    },

    showToast(message, type = 'success') {
        const toast = document.createElement('div');
        toast.className = `fixed bottom-20 left-1/2 transform -translate-x-1/2 px-6 py-3 rounded-lg text-white z-50 ${
            type === 'success' ? 'bg-green-500' : 'bg-red-500'
        }`;
        toast.textContent = message;
        document.body.appendChild(toast);

        setTimeout(() => {
            toast.remove();
        }, 3000);
    },

    formatCurrency(amount) {
        return new Intl.NumberFormat('th-TH', {
            minimumFractionDigits: 0,
            maximumFractionDigits: 0
        }).format(amount);
    },

    formatDate(dateString) {
        return new Date(dateString).toLocaleDateString('th-TH', {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
    },

    checkAuth() {
        if (!TokenService.isLoggedIn()) {
            window.location.href = 'login.html';
            return false;
        }
        return true;
    },

    checkAdmin() {
        const user = TokenService.getUser();
        if (!user || !['admin', 'barista'].includes(user.role)) {
            window.location.href = 'product-card.html';
            return false;
        }
        return true;
    }
};

// Initialize cart badge on page load
document.addEventListener('DOMContentLoaded', () => {
    CartService.updateCartBadge();
});
