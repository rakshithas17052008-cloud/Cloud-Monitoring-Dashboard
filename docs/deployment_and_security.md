# Deployment & Security Guide (Native Windows 11 Primary)

## 1. Native Windows 11 Deployment (No Docker Required)

This project runs completely natively on Windows 11 using official signed Windows executables and Python 3.11 — **no Docker Desktop required**.

### Installed Binary Versions (Verified)
- **Python**: `3.11.9` (`.venv`)
- **Prometheus**: `v3.17.0` (`bin\prometheus\prometheus.exe`)
- **Alertmanager**: `v0.35.1` (`bin\alertmanager\alertmanager.exe`)
- **Windows Exporter**: `v0.32.2` (`bin\windows_exporter\windows_exporter.exe`)
- **Grafana Enterprise**: `v13.4.0` (`C:\Program Files\GrafanaLabs\grafana\bin\grafana.exe`)

### Managing the Stack with PowerShell
```powershell
# Start all 5 services in dependency order
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_monitoring.ps1

# Check listening ports & HTTP health endpoints
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_monitoring.ps1

# Restart cleanly (preserves persistent TSDB & Grafana data in data/)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\restart_monitoring.ps1

# Stop all tracked services safely
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop_monitoring.ps1
```

### Port Note for Grafana on Windows
If the Grafana MSI installed **"Run Grafana as a Service"**, that Windows service occupies port `3000` with its default `admin`/`admin` credentials. Setting `GRAFANA_PORT=3001` in `.env` keeps this project's isolated, auto-provisioned Grafana instance cleanly separated on `http://127.0.0.1:3001` with `EXPORTER_HOST=127.0.0.1` so all 5 services bind strictly to localhost (`127.0.0.1`).

### Optional Alternative: Docker Compose
`Dockerfile` and `docker-compose.yml` are retained as an optional alternative for Linux containers, but Docker is **not required** for Windows 11 deployment.

---

## 2. Linux Cloud VM Deployment (Non-AWS)

This stack runs identically on any Linux cloud VM (e.g., DigitalOcean Droplet, Linode/Akamai, Hetzner, Oracle Cloud Free Tier, Google Compute Engine, or a local Ubuntu Server VM).

1. **Provision a Linux VM** (minimum 2 vCPU, 2 GB RAM, 20 GB SSD, Ubuntu 22.04/24.04 LTS).
2. **Install Docker Engine & Compose Plugin** using the official Docker repository.
3. **Clone the repository and configure `.env`**:
   ```bash
   git clone <your-repo-url> cloud-monitoring-dashboard
   cd cloud-monitoring-dashboard
   cp .env.example .env
   chmod 600 .env
   nano .env   # Set strong GRAFANA_ADMIN_PASSWORD
   ```
4. **Launch the stack**:
   ```bash
   docker compose up -d --build
   docker compose ps
   ```
5. **Verify persistence** by restarting a container:
   ```bash
   docker compose restart prometheus grafana
   ```
   Historical TSDB data and Grafana settings persist inside named volumes (`cmd_prometheus_data`, `cmd_grafana_data`, `cmd_alertmanager_data`).

---

## 3. Security Best Practices Implemented

1. **Localhost-only port binding (`127.0.0.1`)**: In `docker-compose.yml`, every service binds strictly to `127.0.0.1` so Prometheus (`:9090`), Alertmanager (`:9093`), Node Exporter (`:9100`), Python Exporter (`:8000`), and Grafana (`:3000`) are **not** publicly reachable from the internet.
2. **Non-root container user**: `Dockerfile` creates and runs as `appuser` rather than `root`.
3. **Externalized secrets via `.env`**: Passwords and tokens are never committed to Git (`.env` is listed in `.gitignore`).
4. **Disabled Grafana self-signup**: `GF_USERS_ALLOW_SIGN_UP=false`.
5. **Read-only config mounts**: Config files and dashboards are mounted with `:ro` in Docker Compose.

### Firewall & Remote Access (Linux VM)

Use `ufw` to block direct external access to internal monitoring ports and expose Grafana only through SSH tunneling or a TLS reverse proxy (Nginx/Caddy):

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp     # SSH only
# Only allow 443 if using a TLS reverse proxy in front of Grafana
sudo ufw allow 443/tcp
sudo ufw enable
```

To view Grafana/Prometheus safely from your laptop without opening ports:

```bash
ssh -L 3000:127.0.0.1:3000 -L 9090:127.0.0.1:9090 user@<vm-ip>
```
