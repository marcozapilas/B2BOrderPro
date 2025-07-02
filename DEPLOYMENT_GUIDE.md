# Homend B2B Catalog - Production Deployment Guide

## Gereksinimler

### Sistem Gereksinimleri
- Ubuntu 20.04+ (önerilen)
- Python 3.11+
- PostgreSQL 13+
- Nginx
- SSL Certificate (Let's Encrypt)
- En az 2GB RAM, 20GB disk

### Domain ve DNS Ayarları
1. Domain'inizi hosting provider'a yönlendirin
2. A Record: `yourdomain.com` → Server IP
3. A Record: `www.yourdomain.com` → Server IP

## Deployment Adımları

### 1. Sunucu Hazırlığı

```bash
# Sunucuyu güncelleyin
sudo apt update && sudo apt upgrade -y

# Gerekli paketleri yükleyin
sudo apt install python3-pip python3-venv nginx postgresql postgresql-contrib supervisor git -y

# PostgreSQL kurulumu
sudo -u postgres createuser --interactive homend_user
sudo -u postgres createdb homend_db
sudo -u postgres psql -c "ALTER USER homend_user PASSWORD '[YOUR_SECURE_PASSWORD]';"
```

### 2. Proje Dosyalarını Transfer Etme

#### Yöntem A: Git ile (Önerilen)
```bash
# Sunucuda
cd /var/www/
sudo git clone https://github.com/[GITHUB_USERNAME]/homend-b2b.git
sudo chown -R $USER:$USER homend-b2b
cd homend-b2b
```

#### Yöntem B: FTP/SFTP ile
- Replit'ten tüm dosyaları indirin
- FileZilla veya WinSCP ile sunucuya yükleyin

### 3. Python Environment Kurulumu

```bash
cd /var/www/homend-b2b
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Environment Variables (.env dosyası)

```bash
# .env dosyası oluşturun
cat > .env << EOF
DATABASE_URL=postgresql://[DB_USER]:[DB_PASSWORD]@localhost/[DB_NAME]
SESSION_SECRET=[YOUR_RANDOM_SECRET_KEY]
BREVO_API_KEY=[YOUR_BREVO_API_KEY]
OPENAI_API_KEY=[YOUR_OPENAI_API_KEY]
FLASK_ENV=production
EOF
```

### 5. Gunicorn Konfigürasyonu

```bash
# gunicorn.conf.py oluşturun
cat > gunicorn.conf.py << EOF
bind = "127.0.0.1:5000"
workers = 4
worker_class = "sync"
timeout = 120
keepalive = 5
max_requests = 1000
max_requests_jitter = 100
preload_app = True
user = "www-data"
group = "www-data"
daemon = False
pidfile = "/tmp/gunicorn.pid"
accesslog = "/var/log/gunicorn/access.log"
errorlog = "/var/log/gunicorn/error.log"
loglevel = "info"
EOF
```

### 6. Nginx Konfigürasyonu

```bash
# Nginx site config'i oluşturun
sudo tee /etc/nginx/sites-available/homend-b2b << EOF
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;
    
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_redirect off;
        
        # Timeout ayarları
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }
    
    # Static files
    location /static/ {
        alias /var/www/homend-b2b/static/;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }
    
    # File uploads
    client_max_body_size 50M;
}
EOF

# Siteyi etkinleştirin
sudo ln -s /etc/nginx/sites-available/homend-b2b /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 7. SSL Certificate (Let's Encrypt)

```bash
# Certbot kurulumu
sudo apt install certbot python3-certbot-nginx -y

# SSL certificate alın
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com

# Otomatik yenileme
sudo crontab -e
# Ekleyin: 0 12 * * * /usr/bin/certbot renew --quiet
```

### 8. Supervisor ile Otomatik Başlatma

```bash
# Supervisor config
sudo tee /etc/supervisor/conf.d/homend-b2b.conf << EOF
[program:homend-b2b]
command=/var/www/homend-b2b/venv/bin/gunicorn --config gunicorn.conf.py main:app
directory=/var/www/homend-b2b
user=www-data
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/supervisor/homend-b2b.log
environment=PATH="/var/www/homend-b2b/venv/bin"
EOF

# Supervisor'ı yeniden başlatın
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start homend-b2b
```

### 9. Database Migration

```bash
cd /var/www/homend-b2b
source venv/bin/activate
python -c "from app import app, db; app.app_context().push(); db.create_all()"
```

### 10. Firewall Ayarları

```bash
sudo ufw allow ssh
sudo ufw allow 'Nginx Full'
sudo ufw enable
```

## Güvenlik Önemleri

### 1. Regular Backups
```bash
# Günlük veritabanı backup
crontab -e
# Ekleyin: 0 2 * * * pg_dump homend_db | gzip > /backup/homend_$(date +\%Y\%m\%d).sql.gz
```

### 2. Log Monitoring
```bash
# Error loglarını kontrol edin
sudo tail -f /var/log/gunicorn/error.log
sudo tail -f /var/log/nginx/error.log
sudo tail -f /var/log/supervisor/homend-b2b.log
```

### 3. Performance Monitoring
```bash
# htop kurulumu
sudo apt install htop
```

## Domain Yönlendirme

### Hosting Provider DNS Ayarları
1. **A Record**: `@` → `SERVER_IP`
2. **A Record**: `www` → `SERVER_IP`
3. **TTL**: 300 (5 dakika)

### Cloudflare Kullanıyorsanız (Önerilen)
1. NS kayıtlarını Cloudflare'e yönlendirin
2. SSL/TLS → Full (strict) seçin
3. Speed → Auto Minify aktif edin

## Maintenance Commands

```bash
# Uygulamayı yeniden başlatma
sudo supervisorctl restart homend-b2b

# Nginx yeniden başlatma
sudo systemctl reload nginx

# Veritabanı backup
pg_dump homend_db > backup.sql

# Log temizleme
sudo truncate -s 0 /var/log/gunicorn/*.log
```

## Sorun Giderme

### Uygulama çalışmıyor
```bash
sudo supervisorctl status homend-b2b
sudo tail -f /var/log/supervisor/homend-b2b.log
```

### Nginx hataları
```bash
sudo nginx -t
sudo tail -f /var/log/nginx/error.log
```

### Database bağlantı sorunu
```bash
sudo -u postgres psql homend_db
\l  # Veritabanlarını listele
\q  # Çıkış
```

## Cost Estimation

### VPS Hosting (DigitalOcean)
- **Basic Droplet**: $6/month (1GB RAM, 25GB SSD)
- **Recommended**: $12/month (2GB RAM, 50GB SSD)
- **Domain**: $10-15/year (.com domain)

### Total: ~$20-25/month

Bu rehberi takip ederek sitenizi başarıyla kendi domain'inize deploy edebilirsiniz!