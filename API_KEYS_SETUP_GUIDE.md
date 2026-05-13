# API Keys Setup Guide

This guide explains all API keys required for the Wealth Market Intelligence Suite and how to obtain them.

---

## 🤖 LLM Configuration

### Architecture Overview

The system uses a **dual-tier LLM architecture**:

```
┌─────────────────────────────────────────────────────────┐
│                    LLM Router                           │
│                                                         │
│  ┌──────────────┐         ┌──────────────┐            │
│  │   PRIMARY    │         │   FALLBACK   │            │
│  │              │         │              │            │
│  │   Ollama     │  ────▶  │  OpenRouter  │            │
│  │   (Local)    │ Circuit │   (Cloud)    │            │
│  │              │ Breaker │              │            │
│  └──────────────┘         └──────────────┘            │
│                                                         │
│  • No API key needed      • Requires API key           │
│  • Free (self-hosted)     • Free tier available        │
│  • Privacy-preserving     • High availability          │
└─────────────────────────────────────────────────────────┘
```

### Models Used

| Task Type | Ollama Model | OpenRouter Fallback |
|-----------|--------------|---------------------|
| Summarization | `mistral:7b-instruct-q4_K_M` | `mistralai/mistral-7b-instruct` |
| Sentiment | `mistral:7b-instruct-q4_K_M` | `mistralai/mistral-7b-instruct` |
| Extraction | `mistral:7b-instruct-q4_K_M` | `mistralai/mistral-7b-instruct` |
| Contradiction | `qwen2.5:7b` | `meta-llama/llama-3-8b-instruct` |
| Lightweight | `qwen2.5:3b` | `microsoft/phi-3-mini-128k-instruct` |

---

## 🔑 Required API Keys

### 1. OpenRouter API Key (LLM Fallback)

**Purpose**: Fallback LLM provider when Ollama is unavailable

**How to Get**:
1. Go to https://openrouter.ai
2. Sign up for a free account
3. Navigate to "Keys" section
4. Click "Create Key"
5. Copy the key (starts with `sk-or-v1-`)

**Free Tier**:
- ✅ Yes, free tier available
- Limited credits per month
- Rate limits apply

**Configuration**:
```bash
OPENROUTER_API_KEY=sk-or-v1-abc123def456...
```

**Cost** (if exceeding free tier):
- Pay-per-token pricing
- Varies by model
- Typically $0.001-0.01 per 1K tokens

**Optional**: You can run without this key if Ollama is always available, but it's recommended for production reliability.

---

### 2. NewsAPI Key (Sentiment Analysis)

**Purpose**: Fetch news headlines for sentiment analysis

**How to Get**:
1. Go to https://newsapi.org
2. Click "Get API Key"
3. Sign up for a free account
4. Copy your API key from the dashboard

**Free Tier**:
- ✅ Yes, free tier available
- 100 requests per day
- 1 month of historical data
- No credit card required

**Configuration**:
```bash
NEWSAPI_KEY=abc123def456ghi789...
```

**Limitations**:
- 100 requests/day (sufficient for ~100 analyses)
- News articles from last 30 days only
- Some sources may be restricted

**Alternative**: The system can fall back to GNews API if NewsAPI is unavailable.

---

### 3. Reddit API Credentials (Sentiment Analysis)

**Purpose**: Fetch Reddit posts for social sentiment analysis

**How to Get**:
1. Go to https://www.reddit.com/prefs/apps
2. Log in to your Reddit account
3. Scroll to "Developed Applications"
4. Click "Create App" or "Create Another App"
5. Fill in the form:
   - **Name**: Wealth Intel Suite
   - **App type**: Select "script"
   - **Description**: Financial sentiment analysis
   - **About URL**: (leave blank)
   - **Redirect URI**: http://localhost:8000
6. Click "Create app"
7. Copy the credentials:
   - **Client ID**: Under the app name (14 characters)
   - **Client Secret**: Next to "secret" label

**Free Tier**:
- ✅ Yes, completely free
- 100 requests per minute
- No credit card required

**Configuration**:
```bash
REDDIT_CLIENT_ID=abc123def456gh
REDDIT_CLIENT_SECRET=xyz789abc123def456ghi789jkl012
REDDIT_USER_AGENT=WealthIntelSuite/1.0
```

**Subreddits Used**:
- r/investing
- r/stocks
- r/wallstreetbets

---

### 4. Database Passwords (Infrastructure)

**Purpose**: Secure access to PostgreSQL and Redis

**How to Set**:
1. Generate strong passwords (20+ characters)
2. Use a password manager or generator
3. Never use default passwords in production

**Configuration**:
```bash
POSTGRES_PASSWORD=your_strong_postgres_password_here
REDIS_PASSWORD=your_strong_redis_password_here
```

**Recommendations**:
- Use different passwords for each service
- Include uppercase, lowercase, numbers, and symbols
- Minimum 20 characters
- Rotate passwords regularly in production

**Example Generation** (Linux/Mac):
```bash
# Generate a strong password
openssl rand -base64 32
```

---

## 📝 Complete .env File Template

Create a `.env` file in the `backend/` directory:

```bash
# ============================================================
# Personalized Wealth & Market Intelligence Suite
# ============================================================

# Application
ENVIRONMENT=development
DEBUG=false
CORS_ORIGINS=["http://localhost:3000"]

# PostgreSQL
POSTGRES_HOST=postgresql
POSTGRES_PORT=5432
POSTGRES_DB=wealth_intel
POSTGRES_USER=postgres
POSTGRES_PASSWORD=CHANGE_ME_STRONG_PASSWORD_HERE

# Redis
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=CHANGE_ME_STRONG_PASSWORD_HERE
REDIS_DB_CACHE=0
REDIS_DB_BROKER=1

# ChromaDB
CHROMADB_HOST=chromadb
CHROMADB_PORT=8000

# Ollama (local LLM server)
OLLAMA_BASE_URL=http://ollama:11434

# OpenRouter (fallback LLM)
OPENROUTER_API_KEY=sk-or-v1-YOUR_KEY_HERE

# NewsAPI
NEWSAPI_KEY=YOUR_NEWSAPI_KEY_HERE

# Reddit API
REDDIT_CLIENT_ID=YOUR_CLIENT_ID_HERE
REDDIT_CLIENT_SECRET=YOUR_CLIENT_SECRET_HERE
REDDIT_USER_AGENT=WealthIntelSuite/1.0
```

---

## 🚀 Quick Start

### Step 1: Copy Template
```bash
cd backend
cp .env.example .env
```

### Step 2: Edit .env
```bash
nano .env  # or use your preferred editor
```

### Step 3: Fill in API Keys
1. Get OpenRouter key from https://openrouter.ai
2. Get NewsAPI key from https://newsapi.org
3. Get Reddit credentials from https://www.reddit.com/prefs/apps
4. Generate strong passwords for databases

### Step 4: Verify Configuration
```bash
# Check that .env is not tracked by git
git status  # Should NOT show .env

# Verify environment variables are loaded
docker-compose config  # Should show your values (masked)
```

---

## 🔒 Security Best Practices

### DO:
✅ Use `.env` files for local development  
✅ Use Kubernetes Secrets for production  
✅ Rotate API keys regularly  
✅ Use different keys for dev/staging/prod  
✅ Monitor API usage and costs  
✅ Set up billing alerts  

### DON'T:
❌ Commit `.env` files to git  
❌ Share API keys in chat/email  
❌ Use the same password for multiple services  
❌ Use default passwords in production  
❌ Store keys in code or comments  
❌ Log API keys in application logs  

---

## 💰 Cost Breakdown

### Free Tier (Recommended for MVP):
- **Ollama**: Free (self-hosted)
- **OpenRouter**: Free tier (limited credits)
- **NewsAPI**: Free (100 req/day)
- **Reddit API**: Free (100 req/min)
- **Total**: $0/month for ~100 analyses/day

### Paid Tier (Production Scale):
- **OpenRouter**: ~$0.01-0.10 per analysis (if Ollama fails)
- **NewsAPI**: $449/month for unlimited (or stay on free tier)
- **Reddit API**: Free (no paid tier)
- **Infrastructure**: AWS/GCP/Azure costs for hosting
- **Total**: ~$50-500/month depending on scale

---

## 🧪 Testing Without API Keys

You can test the system with limited functionality:

### Without OpenRouter:
- ✅ System works if Ollama is running
- ❌ No fallback if Ollama fails
- **Recommendation**: Get free OpenRouter key for reliability

### Without NewsAPI:
- ✅ System works with Reddit sentiment only
- ❌ No news sentiment analysis
- **Workaround**: Use mock data for testing

### Without Reddit API:
- ✅ System works with NewsAPI sentiment only
- ❌ No social sentiment analysis
- **Workaround**: Use mock data for testing

### Minimal Setup (Testing Only):
```bash
# Only required for basic testing
POSTGRES_PASSWORD=test123
REDIS_PASSWORD=test123
OLLAMA_BASE_URL=http://ollama:11434

# Optional (system will gracefully degrade)
OPENROUTER_API_KEY=
NEWSAPI_KEY=
REDDIT_CLIENT_ID=
REDDIT_CLIENT_SECRET=
```

---

## 🆘 Troubleshooting

### "OpenRouter API key not configured"
- Check `.env` file has `OPENROUTER_API_KEY` set
- Verify key starts with `sk-or-v1-`
- Test key at https://openrouter.ai/playground

### "NewsAPI returned 401 Unauthorized"
- Check `.env` file has `NEWSAPI_KEY` set
- Verify key is valid at https://newsapi.org/account
- Check you haven't exceeded 100 requests/day

### "Reddit authentication failed"
- Check both `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET` are set
- Verify credentials at https://www.reddit.com/prefs/apps
- Ensure app type is "script" not "web app"

### "Ollama connection refused"
- Check Ollama service is running: `docker-compose ps ollama`
- Verify models are downloaded: `docker-compose exec ollama ollama list`
- Pull required models: `docker-compose exec ollama ollama pull mistral:7b-instruct-q4_K_M`

---

## 📚 Additional Resources

- **OpenRouter Docs**: https://openrouter.ai/docs
- **NewsAPI Docs**: https://newsapi.org/docs
- **Reddit API Docs**: https://www.reddit.com/dev/api
- **Ollama Docs**: https://ollama.ai/docs
- **Environment Variables Best Practices**: https://12factor.net/config

---

## 🎯 Summary

**Minimum Required** (for basic functionality):
1. ✅ Database passwords (generate strong passwords)
2. ✅ Ollama running locally (no API key needed)

**Recommended** (for production):
1. ✅ OpenRouter API key (free tier)
2. ✅ NewsAPI key (free tier)
3. ✅ Reddit API credentials (free)

**Total Setup Time**: ~15 minutes  
**Total Cost**: $0/month (free tiers)

---

*Last Updated: May 12, 2026*
