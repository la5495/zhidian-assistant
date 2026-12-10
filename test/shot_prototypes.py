"""对 原型图/ 下所有页面截图并收集控制台错误。"""
import asyncio
import os
import sys

from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8123"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_diag")
PAGES = [
    ("index", "/index.html", 1800),
    ("login", "/login.html", 1200),
    ("chat", "/chat.html", 3200),
    ("resume", "/resume.html", 2000),
    ("jobs", "/jobs.html", 1700),
    ("job-detail", "/job-detail.html", 1400),
]

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(viewport={"width": 1440, "height": 980}, locale="zh-CN")
        for name, path, wait in PAGES:
            page = await ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(f"console[{m.type}] {m.text}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(f"pageerror {e}"))
            try:
                await page.goto(BASE + path, wait_until="networkidle", timeout=30000)
                await page.wait_for_timeout(wait)
                # 先逐步滚动到底部，触发所有 [data-reveal] 入场动画
                await page.evaluate("""async () => {
                  const step = 400;
                  for (let y = 0; y < document.body.scrollHeight; y += step) {
                    window.scrollTo(0, y);
                    await new Promise((r) => setTimeout(r, 150));
                  }
                  window.scrollTo(0, document.body.scrollHeight);
                }""")
                await page.wait_for_timeout(1300)
                await page.evaluate("window.scrollTo(0, 0)")
                await page.wait_for_timeout(1000)
                file = os.path.join(OUT, f"shot_{name}.png")
                await page.screenshot(path=file, full_page=True)
                print(f"[OK] {name:12s} -> {file}  ({os.path.getsize(file)//1024} KB)")
                for e in errors:
                    print("     ", e[:200])
            except Exception as exc:
                print(f"[FAIL] {name}: {type(exc).__name__} {exc}")
            finally:
                await page.close()
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
