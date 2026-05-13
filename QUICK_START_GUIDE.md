# 🚀 Quick Start Guide

## Personalized Wealth & Market Intelligence Suite

Your AI-powered stock analysis system is **READY TO USE**!

---

## ✅ System Status: OPERATIONAL

All services are running and healthy:
- ✅ Database initialized
- ✅ LLM models loaded (9.1 GB)
- ✅ API configured with NewsAPI
- ✅ Frontend ready
- ✅ Monitoring active

---

## 🎯 How to Use

### Option 1: Web Interface (Recommended)

1. **Open your browser:**
   ```
   http://localhost
   ```
   or
   ```
   http://localhost:3000
   ```

2. **Enter a stock ticker:**
   - Example: `AAPL` (Apple Inc.)
   - Example: `MSFT` (Microsoft Corporation)
   - Example: `TSLA` (Tesla Inc.)

3. **Watch the magic happen:**
   - Real-time agent execution updates
   - SEC filing analysis with citations
   - News sentiment analysis
   - Technical indicators
   - AI-generated summary

4. **Review results:**
   - Comprehensive analysis report
   - Source citations
   - Confidence scores
   - Cached results for faster access

---

### Option 2: API (For Developers)

#### Start an Analysis
```bash
curl -X POST http://localhost/api/v1/analysis \
  -H "Content-Type: application/json" \
  -d '{
    "ticker": "AAPL",
    "company_name": "Apple Inc."
  }'
```

Response:
```json
{
  "session_id": "uuid-here",
  "status": "pending",
  "message": "Analysis started"
}
```

#### Check Status
```bash
curl http://localhost/api/v1/analysis/{session_id}
```

#### Stream Real-Time Updates (SSE)
```bash
curl -N http://localhost/api/v1/analysis/{session_id}/stream
```

---

## 📊 Monitoring

### Grafana Dashboards
```
http://localhost:3001
```

**Login:** admin / admin

**Available Dashboards:**
1. System Overview - Overall health and performance
2. Agent Performance - Individual agent metrics
3. Cache Efficiency - Redis hit rates
4. API Latency - Response time distribution

---

## 🔍 What the System Does

### 1. SEC Filer Agent (10-15 seconds)
- Downloads latest 10-K/10-Q filings from SEC EDGAR
- Parses and chunks documents
- Creates vector embeddings
- Performs RAG-based analysis
- Extracts key financial metrics

### 2. Sentiment Analyst (5-8 seconds)
- Fetches recent news articles (NewsAPI)
- Analyzes sentiment (positive/negative/neutral)
- Aggregates sentiment scores
- Identifies trending topics

### 3. Technical Analyst (3-5 seconds)
- Fetches historical price data (Yahoo Finance)
- Calculates technical indicators:
  - RSI (Relative Strength Index)
  - MACD (Moving Average Convergence Divergence)
  - Bollinger Bands
  - Moving Averages (SMA, EMA)
- Generates buy/sell/hold signals

### 4. Critic Agent (2-3 seconds)
- Validates claims from other agents
- Detects contradictions
- Checks for hallucinations
- Assigns confidence scores

### 5. Orchestrator (5-8 seconds)
- Coordinates all agents
- Generates AI summary
- Combines insights
- Produces final report

**Total Time:** 30-60 seconds (first run)  
**Cached Time:** < 100ms (subsequent runs within 30 minutes)

---

## 💡 Tips

### For Best Results:
1. **Use well-known tickers** - Better data availability
2. **Wait for completion** - Don't refresh during analysis
3. **Check cache indicator** - Green = cached, faster results
4. **Review citations** - Click to see source documents

### Performance:
- First analysis: 30-60 seconds
- Cached analysis: < 1 second
- Cache expires: 30 minutes
- Concurrent analyses: Supported (Celery workers)

---

## 🛠️ Common Commands

### View Logs
```bash
# All services
docker compose logs -f

# Specific service
docker compose logs -f fastapi-backend
docker compose logs -f nextjs-frontend
docker compose logs -f ollama
```

### Restart Services
```bash
# All services
docker compose restart

# Specific service
docker compose restart fastapi-backend
```

### Stop System
```bash
docker compose down
```

### Start System
```bash
docker compose up -d
```

### Check Status
```bash
docker compose ps
```

---

## 📈 Example Analysis Flow

1. **User enters:** `AAPL`
2. **System checks cache:** Miss (first time)
3. **Orchestrator starts:** Creates session
4. **Agents execute in parallel:**
   - SEC Filer: Analyzing 10-K filing...
   - Sentiment: Fetching news articles...
   - Technical: Calculating indicators...
5. **Critic validates:** Checking for contradictions...
6. **Orchestrator summarizes:** Generating AI summary...
7. **Results displayed:** Comprehensive report with citations
8. **Cached for 30 minutes:** Next request instant

---

## 🎨 Frontend Features

### Real-Time Updates
- Live agent execution status
- Progress indicators
- Streaming results

### Interactive UI
- Responsive design (mobile-friendly)
- Dark/light mode support
- Accessibility compliant (WCAG 2.1 AA)

### Data Visualization
- Sentiment charts
- Technical indicator graphs
- Confidence scores
- Citation links

---

## 🔐 Security

### Implemented:
- ✅ Prompt injection prevention
- ✅ SSRF protection (allowlist)
- ✅ Input validation
- ✅ Security headers (nginx)
- ✅ Rate limiting
- ✅ SQL injection prevention (parameterized queries)

### For Production:
- Add SSL/TLS certificates
- Configure firewall rules
- Set up authentication
- Enable audit logging
- Implement API keys

---

## 📞 Troubleshooting

### Issue: Analysis takes too long
**Solution:** Check Ollama logs, models may be loading
```bash
docker compose logs ollama
```

### Issue: "Service unavailable"
**Solution:** Check health endpoint
```bash
curl http://localhost/api/v1/health
```

### Issue: Frontend not loading
**Solution:** Check nginx and frontend logs
```bash
docker compose logs nginx
docker compose logs nextjs-frontend
```

### Issue: Database errors
**Solution:** Restart PostgreSQL
```bash
docker compose restart postgresql
```

---

## 🎉 You're All Set!

**Open your browser to:** http://localhost

**Try analyzing:** AAPL, MSFT, GOOGL, TSLA, NVDA, or any US stock ticker

**Enjoy your AI-powered stock analysis system!** 📈🤖

---

## 📚 Additional Resources

- **Full Documentation:** `SYSTEM_LAUNCH_SUCCESS.md`
- **API Docs:** http://localhost/api/v1/docs
- **Project Summary:** `PROJECT_COMPLETION_SUMMARY.md`
- **Accessibility Guide:** `frontend/ACCESSIBILITY.md`

**Questions?** Check the logs or review the documentation!
