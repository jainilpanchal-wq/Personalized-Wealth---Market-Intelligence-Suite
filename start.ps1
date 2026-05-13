# ============================================================
# Wealth Market Intelligence Suite - Startup Script
# ============================================================

Write-Host "🚀 Starting Wealth Market Intelligence Suite..." -ForegroundColor Cyan
Write-Host ""

# Check if Docker is running
Write-Host "Checking Docker..." -ForegroundColor Yellow
try {
    docker info | Out-Null
    Write-Host "✓ Docker is running" -ForegroundColor Green
} catch {
    Write-Host "✗ Docker is not running!" -ForegroundColor Red
    Write-Host "Please start Docker Desktop and try again." -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "Starting all services (this may take 10-20 minutes on first run)..." -ForegroundColor Yellow
Write-Host ""

# Start services
docker compose up -d

Write-Host ""
Write-Host "Waiting for services to be ready..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

# Check service status
Write-Host ""
Write-Host "Service Status:" -ForegroundColor Cyan
docker compose ps

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Next Steps:" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "1. Wait for all services to be 'healthy' (check with: docker compose ps)" -ForegroundColor White
Write-Host ""
Write-Host "2. Download Ollama models (required, ~8GB, 10-15 minutes):" -ForegroundColor White
Write-Host "   docker compose exec ollama ollama pull mistral:7b-instruct-q4_K_M" -ForegroundColor Gray
Write-Host "   docker compose exec ollama ollama pull qwen2.5:7b" -ForegroundColor Gray
Write-Host ""
Write-Host "3. Run database migrations:" -ForegroundColor White
Write-Host "   docker compose exec fastapi-backend alembic upgrade head" -ForegroundColor Gray
Write-Host ""
Write-Host "4. Check system health:" -ForegroundColor White
Write-Host "   curl http://localhost/api/v1/health" -ForegroundColor Gray
Write-Host ""
Write-Host "5. Access the application:" -ForegroundColor White
Write-Host "   Web App:    http://localhost:3000" -ForegroundColor Gray
Write-Host "   API Docs:   http://localhost/docs" -ForegroundColor Gray
Write-Host "   Grafana:    http://localhost:3001 (admin/admin)" -ForegroundColor Gray
Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "View logs: docker compose logs -f" -ForegroundColor Yellow
Write-Host "Stop all:  docker compose down" -ForegroundColor Yellow
Write-Host ""
