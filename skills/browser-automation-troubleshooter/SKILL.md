---
name: "browser-automation-troubleshooter"
description: "Diagnoses and fixes browser automation connection issues (Chrome/Edge extension failures, CDP setup, Playwright/Puppeteer). Invoke when user has trouble connecting browser automation tools, Chrome extension not working, or needs CDP-based browser control setup."
---

# Browser Automation Troubleshooter

## Overview

This skill provides a systematic approach to diagnose and resolve browser automation connection problems, especially Chrome extension connection failures. The core solution is to use **CDP (Chrome DevTools Protocol) direct connection** as a reliable alternative to Chrome extension-based automation.

## When to Use

- Chrome extension for browser automation cannot connect
- Playwright/Puppeteer/Selenium fails to connect to browser
- Need to set up browser remote debugging
- Chrome 136+ remote debugging port not working
- Need Edge browser as alternative automation target
- Any browser automation connection troubleshooting

## Problem Root Causes (Knowledge Base)

### 1. Chrome 136+ Security Policy Change
- **Cause**: From Chrome 136+, `--remote-debugging-port` is ignored when using default user data directory
- **Fix**: Always specify `--user-data-dir` with an independent directory path

### 2. Chrome 137+ Removes `--load-extension`
- **Cause**: Chrome 137+ removed the `--load-extension` command-line switch for security
- **Fix**: Manually install extensions in the debug profile, or use pre-137 Chrome versions

### 3. Headless Mode Doesn't Support Extensions
- **Cause**: Traditional headless mode doesn't support Chrome extensions
- **Fix**: Use `headless=new` mode (Chrome 109+), or avoid extensions in headless mode

### 4. Port Conflicts
- **Cause**: Port 9222 already in use by another Chrome instance
- **Fix**: Use different ports (e.g., 9223 for Edge, 9224 for another Chrome profile)

### 5. Background Chrome Processes
- **Cause**: Existing Chrome processes lock the user data directory
- **Fix**: Kill all Chrome/Edge processes before starting debug mode

## Step-by-Step Troubleshooting Workflow

### Step 1: Environment Check

Run these checks in order:

```bash
# Check Node.js
node --version
npm --version

# Check Playwright
npx playwright --version

# Check Chrome installation
# Windows: check registry or common paths
# C:\Program Files\Google\Chrome\Application\chrome.exe
# C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe

# Check if debug port is listening
# Windows:
netstat -ano | findstr :9222
```

### Step 2: Verify CDP Endpoint

After starting browser with debug port, verify it's working:

```bash
curl http://127.0.0.1:9222/json/version
```

Expected response includes `webSocketDebuggerUrl`:
```json
{
  "Browser": "Chrome/150.0.7871.188",
  "Protocol-Version": "1.3",
  "webSocketDebuggerUrl": "ws://127.0.0.1:9222/devtools/browser/..."
}
```

### Step 3: Try Connection

Use Playwright's `connectOverCDP()` to connect:

```javascript
const { chromium } = require('playwright');

async function testConnection(port = 9222) {
  try {
    const browser = await chromium.connectOverCDP(`http://127.0.0.1:${port}`);
    console.log('Connected! Contexts:', browser.contexts().length);
    const pages = browser.contexts()[0]?.pages() || [];
    console.log('Pages:', pages.length);
    if (pages.length > 0) {
      console.log('Title:', await pages[0].title());
    }
    await browser.close(); // disconnects only
    return true;
  } catch (error) {
    console.error('Connection failed:', error.message);
    return false;
  }
}
```

## Solution: CDP Direct Connection Setup

This is the primary solution that bypasses Chrome extension issues entirely.

### Step 1: Start Browser with Remote Debugging

**Chrome (Windows):**
```cmd
"C:\Program Files\Google\Chrome\Application\chrome.exe" ^
  --remote-debugging-port=9222 ^
  --user-data-dir="C:\chrome-debug-profile" ^
  --no-first-run
```

**Edge (Windows):**
```cmd
"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" ^
  --remote-debugging-port=9223 ^
  --user-data-dir="C:\edge-debug-profile" ^
  --no-first-run
```

**Key parameters:**
| Parameter | Purpose | Required? |
|-----------|---------|-----------|
| `--remote-debugging-port=9222` | Enable CDP on specified port | Yes |
| `--user-data-dir=<path>` | Independent profile directory | Yes (Chrome 136+) |
| `--no-first-run` | Skip first-run wizard | Recommended |
| `--disable-extensions` | Disable extensions (clean debug) | Optional |
| `--headless=new` | New headless mode | Optional |

### Step 2: Connect with Playwright

```javascript
const { chromium } = require('playwright');

class BrowserConnector {
  constructor(options = {}) {
    this.debugPort = options.debugPort || 9222;
    this.browser = null;
    this.context = null;
    this.page = null;
  }

  async connect(cdpUrl) {
    const url = cdpUrl || `http://127.0.0.1:${this.debugPort}`;
    this.browser = await chromium.connectOverCDP(url);
    
    const contexts = this.browser.contexts();
    if (contexts.length > 0) {
      this.context = contexts[0];
      const pages = this.context.pages();
      if (pages.length > 0) this.page = pages[0];
    }
    return this.browser;
  }

  async goto(url) {
    if (!this.page) this.page = await this.newPage(url);
    else await this.page.goto(url);
    return this.page;
  }

  async newPage(url) {
    if (!this.context) this.context = await this.browser.newContext();
    this.page = await this.context.newPage();
    if (url) await this.page.goto(url);
    return this.page;
  }

  async screenshot(path, options = {}) {
    return await this.page.screenshot({ path, ...options });
  }

  async evaluate(expression) {
    return await this.page.evaluate(expression);
  }

  async disconnect() {
    if (this.browser) {
      await this.browser.close(); // disconnects, doesn't close browser
      this.browser = null;
    }
  }
}

// Usage
async function main() {
  const connector = new BrowserConnector({ debugPort: 9222 });
  await connector.connect();
  await connector.goto('https://example.com');
  console.log(await connector.page.title());
  await connector.screenshot('test.png');
  await connector.disconnect();
}
```

### Step 3: Install Dependencies

```bash
npm init -y
npm install playwright
```

## Common Operations Cheat Sheet

### Navigation
```javascript
await page.goto('https://example.com');
await page.goBack();
await page.goForward();
await page.reload();
await page.waitForLoadState('networkidle');
```

### Element Interaction
```javascript
await page.click('button#submit');
await page.fill('input#username', 'myuser');
await page.selectOption('select#country', 'US');
await page.check('input#agree');
await page.uncheck('input#subscribe');
```

### Data Extraction
```javascript
const title = await page.title();
const text = await page.locator('h1').textContent();
const href = await page.locator('a').getAttribute('href');

const data = await page.evaluate(() => {
  return {
    title: document.title,
    links: Array.from(document.querySelectorAll('a')).map(a => a.href)
  };
});
```

### Waiting
```javascript
await page.waitForSelector('#content');
await page.waitForFunction(() => document.readyState === 'complete');
await page.waitForLoadState('domcontentloaded');
await page.waitForLoadState('networkidle');
await page.waitForTimeout(3000); // fixed wait
```

### Multiple Tabs
```javascript
const pages = context.pages(); // get all tabs
const newPage = await context.newPage(); // open new tab
await newPage.bringToFront(); // switch to tab
await newPage.close(); // close tab
```

### Screenshots & PDFs
```javascript
await page.screenshot({ path: 'shot.png', fullPage: true });
await page.screenshot({ path: 'element.png', clip: { x: 0, y: 0, width: 800, height: 600 } });
await page.pdf({ path: 'page.pdf', format: 'A4' });
```

## Troubleshooting Matrix

| Symptom | Likely Cause | Fix |
|---------|-------------|-----|
| `ECONNREFUSED 127.0.0.1:9222` | Debug port not started | Start browser with `--remote-debugging-port` |
| Port starts but can't connect | Missing `--user-data-dir` | Add `--user-data-dir` with independent path |
| `browserContext: page.screenshot: Timeout` | Page not fully loaded | Wait for `networkidle` or increase timeout |
| Chrome won't start with debug port | Existing Chrome processes | Kill all chrome.exe processes first |
| Extension not loading in debug mode | Chrome 137+ removed `--load-extension` | Install extension manually in debug profile |
| Edge same issues as Chrome | Same root causes | Same fixes, just use msedge.exe |
| Login state lost on restart | Using default profile or temp dir | Use persistent `--user-data-dir` |

## Edge Browser as Fallback

When Chrome has issues, Edge (Chromium-based) is a reliable alternative:

```javascript
// Connect to Edge on port 9223
const connector = new BrowserConnector({ debugPort: 9223 });
await connector.connect('http://127.0.0.1:9223');
```

Edge supports the same CDP protocol and most Chrome DevTools features work identically.

## Batch Scripts for Quick Launch

**launch-chrome-debug.bat:**
```batch
@echo off
set CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe
set PORT=9222
set PROFILE=%~dp0chrome-debug-profile

if not exist "%PROFILE%" mkdir "%PROFILE%"

start "" "%CHROME%" --remote-debugging-port=%PORT% --user-data-dir="%PROFILE%" --no-first-run

timeout /t 3 /nobreak >nul
curl -s http://127.0.0.1:%PORT%/json/version
echo.
echo Chrome debug mode started on port %PORT%
pause
```

**launch-edge-debug.bat:**
```batch
@echo off
set EDGE=C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe
set PORT=9223
set PROFILE=%~dp0edge-debug-profile

if not exist "%PROFILE%" mkdir "%PROFILE%"

start "" "%EDGE%" --remote-debugging-port=%PORT% --user-data-dir="%PROFILE%" --no-first-run

timeout /t 3 /nobreak >nul
curl -s http://127.0.0.1:%PORT%/json/version
echo.
echo Edge debug mode started on port %PORT%
pause
```

## Diagnostic Script Template

Create `diagnostic.js` to quickly assess the environment:

```javascript
const http = require('http');
const fs = require('fs');

function checkCDP(port) {
  return new Promise((resolve) => {
    const req = http.request(
      { hostname: '127.0.0.1', port, path: '/json/version', timeout: 3000 },
      (res) => {
        let data = '';
        res.on('data', c => data += c);
        res.on('end', () => {
          try {
            const json = JSON.parse(data);
            resolve({ ok: true, browser: json.Browser, wsUrl: json.webSocketDebuggerUrl });
          } catch {
            resolve({ ok: false });
          }
        });
      }
    );
    req.on('error', () => resolve({ ok: false }));
    req.on('timeout', () => { req.destroy(); resolve({ ok: false }); });
    req.end();
  });
}

async function diagnose() {
  console.log('=== Browser Automation Diagnostic ===\n');
  
  console.log('Node.js:', process.version);
  
  try {
    const pw = require('playwright/package.json');
    console.log('Playwright:', pw.version);
  } catch {
    console.log('Playwright: NOT INSTALLED');
  }
  
  const chrome = await checkCDP(9222);
  console.log('\nChrome (9222):', chrome.ok ? `OK - ${chrome.browser}` : 'Not running');
  
  const edge = await checkCDP(9223);
  console.log('Edge (9223):', edge.ok ? `OK - ${edge.browser}` : 'Not running');
  
  if (!chrome.ok && !edge.ok) {
    console.log('\n--- Fix Instructions ---');
    console.log('Run: launch-chrome-debug.bat (or launch-edge-debug.bat)');
    console.log('Or start manually:');
    console.log('  chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\\debug-profile"');
  }
}

diagnose();
```

## Best Practices

1. **Always use `--user-data-dir`**: Independent profile avoids conflicts and preserves login state
2. **Use different ports for different browsers**: Chrome=9222, Edge=9223, etc.
3. **Disconnect, don't close**: Use `browser.close()` on CDP connections to disconnect without closing the browser
4. **Wait for network idle**: Before screenshots or data extraction, wait for `networkidle`
5. **Error handling**: Wrap operations in try-catch, especially navigation and element interactions
6. **Clean profile periodically**: Debug profiles can grow large over time

## Reference

- [Chrome DevTools Protocol](https://chromedevtools.github.io/devtools-protocol/)
- [Playwright connectOverCDP](https://playwright.dev/docs/api/class-browsertype#browser-type-connect-over-cdp)
- [Playwright Page API](https://playwright.dev/docs/api/class-page)
- [Microsoft Edge WebDriver](https://developer.microsoft.com/microsoft-edge/tools/webdriver/)