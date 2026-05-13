# Browser Cache Clear Instructions

## Problem
The frontend is still trying to connect to `http://localhost:8000` instead of using relative paths through nginx.

## Root Cause
The JavaScript files were built with hardcoded `http://localhost:8000` URLs. Even though we've rebuilt the Docker container, your browser has cached the old JavaScript files.

## Solution: Clear Your Browser Cache

### Method 1: Hard Refresh (Recommended - Fastest)
1. Open the application at `http://localhost`
2. Press **Ctrl + Shift + R** (Windows/Linux) or **Cmd + Shift + R** (Mac)
3. This forces the browser to reload all files from the server, bypassing the cache

### Method 2: Clear Cache via DevTools
1. Open the application at `http://localhost`
2. Press **F12** to open Developer Tools
3. Right-click the refresh button (next to the address bar)
4. Select **"Empty Cache and Hard Reload"**

### Method 3: Use Incognito/Private Mode (For Testing)
1. Open a new Incognito/Private window:
   - Chrome: **Ctrl + Shift + N**
   - Firefox: **Ctrl + Shift + P**
   - Edge: **Ctrl + Shift + N**
2. Navigate to `http://localhost`
3. This will load the page without any cached files

### Method 4: Clear All Browser Data (Nuclear Option)
1. Open browser settings
2. Find "Clear browsing data" or "Privacy and security"
3. Select "Cached images and files"
4. Clear data for "Last hour" or "All time"
5. Reload `http://localhost`

## Verification
After clearing the cache, the application should work correctly. You should NOT see any errors about:
- CORS policy blocking requests
- Failed to fetch from `localhost:8000`
- Content Security Policy violations

## Technical Details
- The frontend was rebuilt without the `.env.local` file
- All API calls now use relative paths (empty string for `NEXT_PUBLIC_API_URL`)
- Requests go through nginx at `http://localhost` which proxies to the backend
- The browser cache was holding onto the old JavaScript files with hardcoded URLs

## If It Still Doesn't Work
If you've tried all the above methods and it still doesn't work, please:
1. Check the browser console (F12) for any error messages
2. Verify all Docker containers are running: `docker compose ps`
3. Check nginx logs: `docker compose logs nginx`
4. Try a different browser entirely
