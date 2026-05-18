const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');

async function delay(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

async function run() {
    console.log("Starting backend...");
    const backend = spawn('python', ['-m', 'uvicorn', 'main:app', '--reload', '--port', '8000'], {
        cwd: path.join(__dirname, '..', 'Fast Api Backend'),
        shell: true
    });

    console.log("Starting frontend...");
    const frontend = spawn('python', ['-m', 'streamlit', 'run', 'app.py', '--server.port', '8501', '--server.headless', 'true'], {
        cwd: path.join(__dirname, '..', 'test_frontend_streamlit'),
        shell: true
    });

    // Wait for servers to start
    console.log("Waiting for servers to boot up (25 seconds)...");
    await delay(25000);

    console.log("Launching browser to capture screenshots...");
    const browser = await chromium.launch({ headless: true });
    const context = await browser.newContext({
        viewport: { width: 1280, height: 1080 },
        deviceScaleFactor: 2 // High resolution
    });
    const page = await context.newPage();

    try {
        await page.goto('http://localhost:8501', { waitUntil: 'networkidle' });
        await delay(5000); // Wait for Streamlit to render models and data

        // Take Homepage screenshot
        const screenshotDir = path.join(__dirname, '..', 'generated_images', 'screenshots');
        fs.mkdirSync(screenshotDir, { recursive: true });
        
        await page.screenshot({ path: path.join(screenshotDir, 'homepage.png') });
        console.log("Homepage screenshot captured.");

        // Simulate query
        await page.fill('input[type="text"]', 'luxury beach resort in Bali with pool and no smoking');
        await page.press('input[type="text"]', 'Enter');
        
        console.log("Waiting for search results (10 seconds)...");
        await delay(10000); // Wait for backend processing and UI render
        
        // Take Search Results screenshot
        await page.screenshot({ path: path.join(screenshotDir, 'search_results.png'), fullPage: true });
        console.log("Search results screenshot captured.");

    } catch (e) {
        console.error("Error during playwright execution:", e);
    } finally {
        await browser.close();
        
        console.log("Shutting down servers...");
        backend.kill();
        frontend.kill();
        process.exit(0);
    }
}

run();
