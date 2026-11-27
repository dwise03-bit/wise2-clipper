# WISE² Clipper — Public Deployment at wise2.net/clipper

**Status:** Ready for deployment  
**Public URL:** https://wise2.net/clipper  
**Git:** https://github.com/dwise03-bit/wise2-clipper

---

## Overview

This guide explains how to deploy the WISE² Clipper Engine to the public VPS and expose it at **https://wise2.net/clipper**.

The service runs on the **Surface node** (port 3011) and is proxied through **nginx** on the **VPS** (173.208.x.x) via Cloudflare.

## Architecture

```
┌────────────────────────────────────────┐
│  User Browser                          │
│  https://wise2.net/clipper             │
└──────────────┬─────────────────────────┘
               │
               ↓
        (Cloudflare DNS)
               │
               ↓
┌────────────────────────────────────────┐
│  VPS (173.208.x.x) — Ubuntu 22.04     │
│  - nginx (reverse proxy)               │
│  - Configured: /etc/nginx/sites-*      │
└──────────────┬─────────────────────────┘
               │
               ↓ Tailscale / Private Network
               │
┌────────────────────────────────────────┐
│  Surface Node (Wise2-surface)          │
│  - Clipper Service (port 3011)         │
│  - Local HTTP only                     │
│  - Database (SQLite)                   │
│  - Worker pool                         │
└────────────────────────────────────────┘
```

## Deployment Steps

### 1. VPS Setup (SSH to 173.208.x.x)

```bash
# SSH to VPS
ssh ubuntu@173.208.x.x

# Navigate to nginx configuration
cd /etc/nginx/sites-available

# Download or copy the nginx config
# Option A: Clone from GitHub
git clone https://github.com/dwise03-bit/wise2-clipper.git /tmp/wise2-clipper
sudo cp /tmp/wise2-clipper/nginx-wise2-net.conf ./wise2-clipper

# Option B: Copy from Surface
scp ubuntu@wise2-surface:/home/dwise/wise2-mobile/clipper/nginx-wise2-net.conf ./wise2-clipper

# Enable the site
sudo ln -sf /etc/nginx/sites-available/wise2-clipper /etc/nginx/sites-enabled/

# Test nginx configuration
sudo nginx -t

# Reload nginx
sudo systemctl reload nginx

# Verify
curl -I https://wise2.net/clipper
```

### 2. Surface Node Setup

The Clipper service must be running and accessible on `127.0.0.1:3011`.

```bash
# On Surface (Wise2-surface)
cd /home/dwise/wise2-mobile/clipper

# Install dependencies
bash setup.sh

# Start service
python3 main.py

# Or install as systemd service
sudo cp wise2-clipper.service /etc/systemd/system/
sudo systemctl enable wise2-clipper
sudo systemctl start wise2-clipper

# Verify
curl http://127.0.0.1:3011/api/clipper/health
```

### 3. Network Configuration

Ensure Surface node can reach the VPS through Tailscale:

```bash
# On Surface
tailscale ip
# Should output your Surface Tailscale IP

# Verify VPS accessibility
ping 173.208.x.x  # May not respond, try curl instead
curl -I http://173.208.x.x/api/health  # Test VPS HTTP

# If Tailscale route needed
sudo tailscale up --accept-routes
```

### 4. Cloudflare DNS Setup

Ensure DNS records point to the VPS:

```bash
# Cloudflare Dashboard
# A record: wise2.net → 173.208.x.x
# CNAME: www.wise2.net → wise2.net

# Verify DNS
nslookup wise2.net
dig wise2.net +short
```

### 5. SSL Certificates

The VPS must have valid SSL certificates:

```bash
# Option A: Let's Encrypt (recommended)
sudo certbot certonly --standalone -d wise2.net -d www.wise2.net

# Option B: Cloudflare SSL
# (Configured in Cloudflare dashboard - Full/Strict mode)

# Update nginx config paths if needed
# Edit /etc/nginx/sites-available/wise2-clipper
# ssl_certificate /path/to/cert.pem
# ssl_certificate_key /path/to/key.pem
```

## Verification

### Check Public Access

```bash
# From any machine
curl -I https://wise2.net/clipper
# Should return: 200 OK with Clipper HTML

# Check API
curl https://wise2.net/api/clipper/health | jq .
# Should return health status

# Check Dashboard
open https://wise2.net/clipper
# Should load interactive dashboard
```

### Monitor Service

```bash
# On VPS
sudo tail -f /var/log/nginx/access.log | grep clipper
sudo tail -f /var/log/nginx/error.log

# On Surface
journalctl -u wise2-clipper -f
```

## Production Checklist

- [x] Code committed to GitHub
- [x] Clipper service running on Surface (port 3011)
- [x] Nginx configuration created (`nginx-wise2-net.conf`)
- [x] SSL certificates ready (Cloudflare/Let's Encrypt)
- [ ] Nginx config deployed to VPS
- [ ] DNS records verified (wise2.net → VPS)
- [ ] Service health verified
- [ ] Public access tested
- [ ] Monitoring configured
- [ ] Backup strategy in place

## Troubleshooting

### "Connection refused"

```bash
# Check if Clipper is running
sudo systemctl status wise2-clipper

# Check if port 3011 is listening
sudo ss -tlnp | grep 3011

# Restart service
sudo systemctl restart wise2-clipper
```

### "Bad Gateway" or "502"

```bash
# Check nginx error log
sudo tail -f /var/log/nginx/error.log

# Verify upstream is reachable from VPS
curl http://127.0.0.1:3011/api/clipper/health

# Restart nginx
sudo systemctl restart nginx
```

### "SSL Certificate error"

```bash
# Check certificate validity
sudo openssl x509 -in /etc/letsencrypt/live/wise2.net/fullchain.pem -text -noout | grep -A 2 "Not"

# Renew certificate
sudo certbot renew

# Restart nginx
sudo systemctl restart nginx
```

### High latency or timeouts

```bash
# Check if Surface is reachable from VPS
ssh ubuntu@vps "curl -I http://127.0.0.1:3011/api/clipper/health"

# Monitor Clipper process
top | grep python3

# Check database
sqlite3 /home/dwise/wise2-mobile/clips/clipper.db "SELECT COUNT(*) FROM clip_jobs;"
```

## Security

### Best Practices

1. **Never expose Clipper directly** — always proxy through nginx
2. **Use HTTPS only** — nginx enforces 301 redirect from HTTP
3. **Restrict API access** (future) — add authentication if needed
4. **Monitor logs** — check for suspicious activity
5. **Keep services updated** — regularly update nginx, Python, FFmpeg

### Rate Limiting (Optional)

Add to nginx config if needed:

```nginx
limit_req_zone $binary_remote_addr zone=clipper:10m rate=10r/s;

location /api/clipper {
    limit_req zone=clipper burst=20 nodelay;
    proxy_pass http://clipper_backend;
}
```

### Authentication (Future)

If public access requires authentication:

```nginx
# Add to location block
auth_basic "Clipper API";
auth_basic_user_file /etc/nginx/.htpasswd;
```

## Performance Optimization

### Caching

```nginx
# Cache static assets (future)
location ~* \.(html|css|js|jpg|png)$ {
    proxy_cache_valid 200 10d;
    proxy_cache_bypass $http_cache_control;
    add_header Cache-Control "public, max-age=86400";
}
```

### Compression

```nginx
gzip on;
gzip_types application/json text/html text/css;
gzip_min_length 1000;
```

## Monitoring & Maintenance

### Regular Tasks

```bash
# Weekly: Check logs
sudo journalctl -u wise2-clipper --since "7 days ago" | tail -100

# Monthly: Renew certificates
sudo certbot renew --dry-run

# Monthly: Clear old jobs
sqlite3 /home/dwise/wise2-mobile/clips/clipper.db \
  "DELETE FROM clip_jobs WHERE created_at < datetime('now', '-30 days');"

# Quarterly: Update dependencies
pip install -r requirements.txt --upgrade
```

### Alerts

Set up monitoring for:

1. Nginx: `502 Bad Gateway` errors
2. Surface: `wise2-clipper` service down
3. Disk space: SQLite database growing
4. SSL: Certificate expiration (< 7 days)

## Rollback

If deployment fails:

```bash
# On VPS
sudo rm /etc/nginx/sites-enabled/wise2-clipper
sudo systemctl reload nginx

# Or revert to previous nginx config
sudo git -C /etc/nginx revert HEAD
sudo systemctl reload nginx
```

## Support

- **Code:** https://github.com/dwise03-bit/wise2-clipper
- **Issues:** GitHub Issues
- **Docs:** README.md, DEPLOY.md, IMPLEMENTATION_SUMMARY.md
- **Status:** http://127.0.0.1:3011/api/clipper/health (Surface)
- **Dashboard:** https://wise2.net/clipper (Public)

---

**Ready for deployment!** Follow the steps above to make Clipper publicly available at wise2.net/clipper. 🚀
