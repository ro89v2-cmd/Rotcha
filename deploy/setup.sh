#!/bin/bash
# Rotcha Server Setup Script
# Run as root on a fresh Ubuntu 22.04 droplet
# Usage: sudo bash setup.sh YOUR_DOMAIN.com

set -e

DOMAIN=${1:?"Usage: sudo bash setup.sh YOUR_DOMAIN.com"}
APP_DIR="/opt/rotcha"
APP_USER="rotcha"

echo "=== Rotcha Server Setup ==="
echo "Domain: $DOMAIN"
echo ""

# 1. System updates & dependencies
echo ">>> Installing system packages..."
apt update && apt upgrade -y
apt install -y python3 python3-pip python3-venv nginx certbot python3-certbot-nginx ufw git

# 2. Firewall
echo ">>> Configuring firewall..."
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw --force enable

# 3. Create app user
echo ">>> Creating app user..."
if ! id "$APP_USER" &>/dev/null; then
    useradd --system --create-home --shell /bin/bash "$APP_USER"
fi

# 4. Create directory structure
echo ">>> Setting up directories..."
mkdir -p "$APP_DIR"/{backend,frontend,data}
mkdir -p /var/log/rotcha

# 5. Copy application files (assumes repo is in current directory)
echo ">>> Copying application files..."
if [ -d "./backend" ]; then
    cp -r ./backend/* "$APP_DIR/backend/"
    cp -r ./js ./css ./images ./*.html "$APP_DIR/frontend/" 2>/dev/null || true
else
    echo "WARNING: No application files found in current directory."
    echo "Copy your files manually to $APP_DIR/backend/ and $APP_DIR/frontend/"
fi

# 6. Python virtual environment & dependencies
echo ">>> Setting up Python environment..."
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --upgrade pip
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/backend/requirements.txt"

# 7. Environment file
echo ">>> Creating .env file..."
if [ ! -f "$APP_DIR/.env" ]; then
    SECRET=$(python3 -c "import secrets; print(secrets.token_hex(32))")
    cat > "$APP_DIR/.env" << EOF
SECRET_KEY=$SECRET
DATABASE_URL=sqlite:////$APP_DIR/data/rotcha.db
ALLOWED_ORIGINS=https://$DOMAIN,https://www.$DOMAIN
DEBUG=false
ACCESS_TOKEN_EXPIRE_MINUTES=480
EOF
    echo ".env created with generated SECRET_KEY"
else
    echo ".env already exists, skipping"
fi

# 8. Set ownership
echo ">>> Setting permissions..."
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
chown -R "$APP_USER:$APP_USER" /var/log/rotcha

# 9. Systemd service
echo ">>> Installing systemd service..."
cp "$APP_DIR/backend/../deploy/rotcha.service" /etc/systemd/system/rotcha.service 2>/dev/null || \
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

systemctl daemon-reload
systemctl enable rotcha
systemctl start rotcha

# 10. Nginx config
echo ">>> Configuring Nginx..."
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

# 11. SSL with Certbot
echo ">>> Setting up SSL certificate..."
certbot --nginx -d "$DOMAIN" -d "www.$DOMAIN" --non-interactive --agree-tos --email "admin@$DOMAIN" --redirect

# 12. Seed initial data
echo ">>> Seeding database..."
# Temporarily enable debug for seeding
sed -i 's/DEBUG=false/DEBUG=true/' "$APP_DIR/.env"
systemctl restart rotcha
sleep 3
curl -s -X POST "http://127.0.0.1:8000/seed" || echo "Seed may have already been run"
sed -i 's/DEBUG=true/DEBUG=false/' "$APP_DIR/.env"
systemctl restart rotcha

echo ""
echo "=== Setup Complete ==="
echo "Visit: https://$DOMAIN"
echo ""
echo "Check status:  systemctl status rotcha"
echo "View logs:     journalctl -u rotcha -f"
echo "Nginx logs:    tail -f /var/log/nginx/access.log"
echo "App logs:      tail -f /var/log/rotcha/error.log"
