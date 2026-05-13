# How to Run the Wealth & Market Intelligence Suite

## Prerequisites

Before running the system, ensure you have:

1. **Docker Desktop** installed and running
   - Windows: Docker Desktop for Windows
   - Mac: Docker Desktop for Mac
   - Linux: Docker Engine + Docker Compose

2. **Minimum System Requirements**
   - 16 GB RAM (recommended)
   - 50 GB free disk space
   - Internet connection (for downloading Docker images and Ollama models)

3. **Ports Available**
   - Port 80 (nginx - main application)
   - Port 443 (nginx - HTTPS, optional)
   - Port 3001 (Grafana monitoring)

## Step-by-Step Instructions

### Step 1: Navigate to Project Directory

Open a terminal/command prompt and navigate to the project directory:

```bash
cd "C:\Personalized Wealth & Market Intelligence Suite"
```

Or wherever you have the project located.

### Step 2: Start All Services

Run the following command to start all Docker containers:

```bash
docker compose up -d --build
```

**What this does:**
- `-d` runs containers in detached mode (background)
- `--build` rebuilds images if there are any changes
- Starts all 11 services: nginx, frontend, backend, database, redis, chromadb, ollama, celery workers, prometheus, grafana

**Expected output:**
```
[+] Running 11/11
 ✔ Container postgresql          Started
 ✔ Container redis               Started
 ✔ Container chromadb            Started
 ✔ Container ollama              Started
 ✔ Container fastapi-backend     Started
 ✔ Container nextjs-frontend     Started
 ✔ Container nginx               Started
 ✔ Container celery-worker-1     Started
 ✔ Container celery-worker-2     Started
 ✔ Container prometheus          Started
 ✔ Container grafana             Started
```

**This will take 5-10 minutes on first run** as it needs to:
- Download Docker images
- Build the frontend and backend
- Initialize databases
- Download Ollama AI models (9+ GB)

### Step 3: Monitor the Startup

Check the status of all containers:

```bash
docker compose ps
```

All containers should show `Up` status. Wait until the backend shows `(healthy)`.

To watch the logs in real-time:

```bash
docker compose logs -f
```

Press `Ctrl+C` to stop watching logs (containers keep running).

### Step 4: Wait for Ollama Models to Download

The system needs to download AI models. Check the Ollama logs:

```bash
docker compose logs ollama
```

You should see messages about downloading models. This can take 10-20 minutes depending on your internet speed.

### Step 5: Verify System is Ready

Check that all services are healthy:

```bash
docker compose ps
```

Look for:
- `fastapi-backend` - should show `(healthy)`
- `postgresql` - should show `(healthy)`
- `redis` - should show `(healthy)`
- All others should show `Up`

### Step 6: Clear Your Browser Cache (IMPORTANT!)

Before accessing the application, you MUST clear your browser cache:

**Method 1: Hard Refresh (Recommended)**
1. Open your browser
2. Go to `http://localhost`
3. Press **Ctrl + Shift + R** (Windows/Linux) or **Cmd + Shift + R** (Mac)

**Method 2: Use Incognito/Private Mode**
1. Open a new Incognito/Private window
2. Navigate to `http://localhost`

### Step 7: Access the Application

Open your web browser and go to:

```
http://localhost
```

You should see the **Company Analysis** page with a search box.

### Step 8: Test the System

1. Enter a stock ticker symbol (e.g., `AAPL`, `MSFT`, `TSLA`)
2. Click **"Start Analysis"**
3. Wait 30-60 seconds for the analysis to complete
4. View the comprehensive report with:
   - SEC filing analysis
   - Market sentiment
   - Technical indicators
   - AI-generated summary

## Additional Access Points

### Grafana Monitoring Dashboard
- URL: `http://localhost:3001`
- Default credentials:
  - Username: `admin`
  - Password: `admin` (you'll be prompted to change it)

### API Documentation
- Swagger UI: `http://localhost/api/docs`
- ReDoc: `http://localhost/api/redoc`

## Common Commands

### Stop All Services
```bash
docker compose stop
```

### Start All Services (after stopping)
```bash
docker compose start
```

### Restart All Services
```bash
docker compose restart
```

### Stop and Remove All Containers
```bash
docker compose down
```

### Stop and Remove Everything (including volumes)
```bash
docker compose down -v
```
⚠️ **Warning:** This deletes all data including the database!

### View Logs for Specific Service
```bash
docker compose logs <service-name>
```

Examples:
```bash
docker compose logs fastapi-backend
docker compose logs nextjs-frontend
docker compose logs nginx
docker compose logs celery-worker
```

### View Real-time Logs
```bash
docker compose logs -f <service-name>
```

### Rebuild Specific Service
```bash
docker compose build --no-cache <service-name>
docker compose up -d <service-name>
```

Example:
```bash
docker compose build --no-cache nextjs-frontend
docker compose up -d nextjs-frontend
```

## Troubleshooting

### Issue: "Port 80 is already in use"

**Solution:**
1. Stop any other web servers (IIS, Apache, nginx)
2. Or change the port in `docker-compose.yml`:
   ```yaml
   nginx:
     ports:
       - "8080:80"  # Change 80 to 8080
   ```
3. Then access at `http://localhost:8080`

### Issue: "Cannot connect to Docker daemon"

**Solution:**
1. Make sure Docker Desktop is running
2. On Windows, check that Docker Desktop is set to use WSL 2 or Hyper-V

### Issue: Containers keep restarting

**Solution:**
1. Check logs: `docker compose logs <service-name>`
2. Common causes:
   - Insufficient memory (increase Docker memory limit)
   - Port conflicts
   - Missing environment variables

### Issue: "Network error" in browser

**Solution:**
1. **Clear browser cache** (most common issue)
   - Hard refresh: `Ctrl + Shift + R`
   - Or use Incognito mode
2. Check all containers are running: `docker compose ps`
3. Check nginx logs: `docker compose logs nginx`
4. Restart nginx: `docker compose restart nginx`

### Issue: Analysis takes too long or fails

**Solution:**
1. Check Ollama models are downloaded:
   ```bash
   docker compose exec ollama ollama list
   ```
   Should show: `mistral:7b-instruct-q4_K_M` and `qwen2.5:7b`

2. Check backend logs:
   ```bash
   docker compose logs fastapi-backend
   ```

3. Check Celery worker logs:
   ```bash
   docker compose logs celery-worker
   ```

### Issue: Database connection errors

**Solution:**
1. Check PostgreSQL is running:
   ```bash
   docker compose ps postgresql
   ```

2. Check PostgreSQL logs:
   ```bash
   docker compose logs postgresql
   ```

3. Restart PostgreSQL:
   ```bash
   docker compose restart postgresql
   ```

## System Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    User Browser                         │
│                  http://localhost                       │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│                  Nginx (Port 80)                        │
│              Reverse Proxy & Load Balancer             │
└──────────┬──────────────────────────┬───────────────────┘
           │                          │
           ▼                          ▼
┌──────────────────────┐   ┌──────────────────────────────┐
│  Next.js Frontend    │   │   FastAPI Backend            │
│    (Port 3000)       │   │     (Port 8000)              │
└──────────────────────┘   └──────┬───────────────────────┘
                                  │
                    ┌─────────────┼─────────────┐
                    ▼             ▼             ▼
            ┌──────────┐  ┌──────────┐  ┌──────────┐
            │PostgreSQL│  │  Redis   │  │ChromaDB  │
            │          │  │          │  │          │
            └──────────┘  └──────────┘  └──────────┘
                                  │
                                  ▼
                          ┌──────────────┐
                          │    Ollama    │
                          │  AI Models   │
                          └──────────────┘
```

## Performance Tips

1. **Allocate More Memory to Docker**
   - Docker Desktop → Settings → Resources
   - Increase memory to 8-12 GB for better performance

2. **Use SSD Storage**
   - Docker performs better on SSD drives

3. **Close Unnecessary Applications**
   - The AI models are memory-intensive

4. **First Analysis is Slower**
   - Subsequent analyses use caching and are much faster

## Security Notes

⚠️ **This is a development setup. For production:**

1. Change all default passwords in `.env` files
2. Enable HTTPS in nginx configuration
3. Set up proper authentication
4. Use secrets management for API keys
5. Enable firewall rules
6. Regular security updates

## Getting Help

If you encounter issues:

1. Check the logs: `docker compose logs`
2. Verify all containers are running: `docker compose ps`
3. Check the troubleshooting section above
4. Review the error messages in browser console (F12)

## Stopping the System

When you're done:

```bash
docker compose stop
```

This stops all containers but preserves data. To start again:

```bash
docker compose start
```

## Complete Cleanup

To remove everything and start fresh:

```bash
docker compose down -v
docker system prune -a
```

⚠️ **Warning:** This deletes all data, images, and volumes!

---

## Quick Reference

| Command | Description |
|---------|-------------|
| `docker compose up -d` | Start all services |
| `docker compose stop` | Stop all services |
| `docker compose restart` | Restart all services |
| `docker compose ps` | Check status |
| `docker compose logs -f` | Watch logs |
| `docker compose down` | Stop and remove containers |

**Main URL:** http://localhost

**Monitoring:** http://localhost:3001 (Grafana)

**API Docs:** http://localhost/api/docs
