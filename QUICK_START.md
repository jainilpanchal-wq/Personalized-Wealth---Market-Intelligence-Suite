# 🚀 Quick Start Guide

## Prerequisites

1. **Install Docker Desktop for Windows**
   - Download: https://www.docker.com/products/docker-desktop/
   - Install and restart your computer
   - Start Docker Desktop (wait for whale icon to be steady)

2. **Verify Docker is Running**
   ```powershell
   docker --version
   docker compose version
   ```

## Launch the System

### Option 1: Using the Startup Script (Recommended)

```powershell
# Run the startup script
.\start.ps1
```

### Option 2: Manual Commands

```powershell
# Start all services
docker compose up -d

# Check status
docker compose ps

# View logs
docker compose logs -f
```

## Post-Launch Setup (Required)

### 1. Download Ollama Models (~8GB, 10-15 minutes)

```powershell
# Download Mistral model (required for summarization)
docker compose exec ollama ollama pull mistral:7b-instruct-q4_K_M

# Download Qwen model (required for contradiction detection)
docker compose exec ollama ollama pull qwen2.5:7b

# Verify models are downloaded
docker compose exec ollama ollama list
```

### 2. Run Database Migrations

```powershell
docker compose exec fastapi-backend alembic upgrade head
```

### 3. Verify System Health

```powershell
# Check all services are healthy
curl http://localhost/api/v1/health

# Or in PowerShell
Invoke-WebRequest -Uri http://localhost/api/v1/health | Select-Object -ExpandProperty Content
```

## Access the Application

Once all services are running and healthy:

- **Web Application**: http://localhost:3000
- **API Documentation**: http://localhost/docs
- **API Health Check**: http://localhost/api/v1/health
- **Grafana Dashboards**: http://localhost:3001 (admin/admin)
- **Prometheus Metrics**: http://localhost:9090

## Test the System

1. Open http://localhost:3000
2. Enter a ticker symbol: `AAPL`
3. Click "Analyze"
4. Watch real-time progress as 4 agents execute
5. View comprehensive report in ~30-60 seconds

## Common Commands

```powershell
# View all running containers
docker compose ps

# View logs for all services
docker compose logs -f

# View logs for specific service
docker compose logs -f fastapi-backend

# Restart a service
docker compose restart fastapi-backend

# Stop all services
docker compose down

# Stop and remove all data (fresh start)
docker compose down -v

# Check resource usage
docker stats
```

## Troubleshooting

### Services Won't Start

```powershell
# Check logs
docker compose logs

# Restart all services
docker compose restart

# Fresh start
docker compose down -v
docker compose up -d
```

### Port Already in Use

If you see "port is already allocated" errors:

1. Check what's using the port:
   ```powershell
   netstat -ano | findstr :80
   netstat -ano | findstr :3000
   ```

2. Stop the conflicting service or modify ports in `docker-compose.yml`

### Out of Disk Space

```powershell
# Check Docker disk usage
docker system df

# Clean up unused images and containers
docker system prune -a

# Free up at least 15GB before starting
```

### Ollama Models Not Downloading

```powershell
# Check Ollama is running
docker compose ps ollama

# Check Ollama logs
docker compose logs ollama

# Try pulling models again
docker compose exec ollama ollama pull mistral:7b-instruct-q4_K_M
```

### Database Migration Fails

```powershell
# Check PostgreSQL is healthy
docker compose ps postgresql

# Check PostgreSQL logs
docker compose logs postgresql

# Try migration again
docker compose exec fastapi-backend alembic upgrade head
```

## System Requirements

- **OS**: Windows 10/11 64-bit
- **RAM**: 8GB minimum, 16GB recommended
- **Disk**: 15GB free space
- **CPU**: 4 cores recommended
- **Docker Desktop**: Latest version

## What Gets Downloaded

First-time startup downloads:

- **Docker Images**: ~2GB
- **Ollama Models**: ~8GB
- **Total**: ~10GB

## Startup Time

- **First time**: 15-25 minutes (downloads + model pulls)
- **Subsequent starts**: 1-2 minutes

## Architecture

The system runs 9 services:

1. **nginx** - Reverse proxy
2. **nextjs-frontend** - Web UI
3. **fastapi-backend** - API server
4. **celery-worker** - Background tasks (2 replicas)
5. **postgresql** - Database
6. **redis** - Cache & message broker
7. **chromadb** - Vector database
8. **ollama** - Local LLM server
9. **prometheus** - Metrics
10. **grafana** - Dashboards

## Configuration

Your API keys are configured in `backend/.env`:

- ✅ **NewsAPI**: Configured
- ✅ **PostgreSQL**: Configured
- ✅ **Redis**: Configured
- ⚪ **OpenRouter**: Optional (LLM fallback)
- ⚪ **Reddit**: Optional (social sentiment)

## Need Help?

1. Check logs: `docker compose logs -f`
2. Check health: `curl http://localhost/api/v1/health`
3. Restart services: `docker compose restart`
4. Fresh start: `docker compose down -v && docker compose up -d`

## Next Steps

Once the system is running:

1. Test with sample tickers (AAPL, MSFT, TSLA)
2. Explore the Grafana dashboards
3. Review the API documentation
4. Check the monitoring metrics

---

**System Status**: ✅ Ready to launch  
**Configuration**: ✅ Complete  
**Documentation**: ✅ Available

Run `.\start.ps1` to begin!
