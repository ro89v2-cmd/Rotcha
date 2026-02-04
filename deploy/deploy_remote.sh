#!/bin/bash
# Rotcha Deployment Script
# Paste this ENTIRE script into the DigitalOcean Droplet Console
# It will set up everything automatically

set -e
DOMAIN="rotcha.com"
APP_DIR="/opt/rotcha"

echo "========================================="
echo "  Rotcha Deployment - Starting..."
echo "========================================="

# 1. System packages
echo ""
echo ">>> [1/8] Installing system packages..."
apt update -y && apt upgrade -y
apt install -y python3 python3-pip python3-venv nginx certbot python3-certbot-nginx ufw git

# 2. Firewall
echo ""
echo ">>> [2/8] Configuring firewall..."
ufw allow OpenSSH
ufw allow 'Nginx Full'
echo "y" | ufw enable

# 3. Create app user
echo ""
echo ">>> [3/8] Creating app user..."
if ! id "rotcha" &>/dev/null; then
    useradd --system --create-home --shell /bin/bash rotcha
fi

# 4. Clone repo
echo ""
echo ">>> [4/8] Cloning repository..."
mkdir -p "$APP_DIR"
rm -rf "$APP_DIR/backend" "$APP_DIR/frontend" "$APP_DIR/deploy"
cd /tmp
rm -rf Rotcha
git clone https://github.com/ro89v2-cmd/Rotcha.git
cp -r Rotcha/backend "$APP_DIR/backend"
cp -r Rotcha/deploy "$APP_DIR/deploy"
mkdir -p "$APP_DIR/frontend"
cp -r Rotcha/js "$APP_DIR/frontend/js"
cp Rotcha/*.html "$APP_DIR/frontend/"
cp Rotcha/start-server.bat "$APP_DIR/frontend/" 2>/dev/null || true
rm -rf /tmp/Rotcha

# 5. Python environment
echo ""
echo ">>> [5/8] Setting up Python environment..."
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --upgrade pip
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/backend/requirements.txt"

# 6. Environment config
echo ""
echo ">>> [6/8] Creating .env..."
mkdir -p "$APP_DIR/data"
SECRET=$(python3 -c "import secrets; print(secrets.token_hex(32))")
cat > "$APP_DIR/.env" << EOF
SECRET_KEY=$SECRET
DATABASE_URL=sqlite:////$APP_DIR/data/rotcha.db
ALLOWED_ORIGINS=https://$DOMAIN,https://www.$DOMAIN,http://$DOMAIN,http://www.$DOMAIN
DEBUG=true
ACCESS_TOKEN_EXPIRE_MINUTES=480
EOF

# 7. Systemd service
echo ""
echo ">>> [7/8] Setting up systemd service..."
mkdir -p /var/log/rotcha
cat > /etc/systemd/system/rotcha.service << 'SERVICEEOF'
[Unit]
Description=Rotcha Tea & Coffee Ordering System
After=network.target

[Service]
User=rotcha
Group=rotcha
WorkingDirectory=/opt/rotcha/backend
EnvironmentFile=/opt/rotcha/.env
ExecStart=/opt/rotcha/venv/bin/gunicorn main:app \
    --workers 2 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 127.0.0.1:8000 \
    --access-logfile /var/log/rotcha/access.log \
    --error-logfile /var/log/rotcha/error.log
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
SERVICEEOF

chown -R rotcha:rotcha "$APP_DIR"
chown -R rotcha:rotcha /var/log/rotcha
systemctl daemon-reload
systemctl enable rotcha
systemctl start rotcha

echo "Waiting for app to start..."
sleep 4

# Seed database
echo "Seeding database..."
curl -s -X POST http://127.0.0.1:8000/seed
echo ""

# Disable debug after seeding
sed -i 's/DEBUG=true/DEBUG=false/' "$APP_DIR/.env"
systemctl restart rotcha
sleep 2

# 8. Nginx
echo ""
echo ">>> [8/8] Configuring Nginx..."
cat > /etc/nginx/sites-available/rotcha << NGINXEOF
server {
    listen 80;
    server_name $DOMAIN www.$DOMAIN;

    root /opt/rotcha/frontend;
    index index.html;

    location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff|woff2|ttf|eot)$ {
        expires 7d;
        add_header Cache-Control "public, immutable";
    }

    location ~ ^/(auth|categories|products|orders|wallet|inventory|reports|promo|seed|docs|openapi\.json|redoc) {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 60s;
    }

    location / {
        try_files \$uri \$uri/ /index.html;
    }

    location ~ /\. {
        deny all;
    }
}
NGINXEOF

ln -sf /etc/nginx/sites-available/rotcha /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx

echo ""
echo "========================================="
echo "  Rotcha Deployment Complete!"
echo "========================================="
echo ""
echo "  Test via IP:  http://167.71.195.47"
echo ""
echo "  After DNS propagates, run:"
echo "  certbot --nginx -d $DOMAIN -d www.$DOMAIN"
echo ""
echo "  Check status: systemctl status rotcha"
echo "  App logs:     tail -f /var/log/rotcha/error.log"
echo "========================================="
