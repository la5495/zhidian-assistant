"""前端 E2E 冒烟测试（Vite 5173 + FastAPI 8010）。"""
import asyncio
import os
import sys

from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:5173"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_diag")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def log(name, ok=True, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(viewport={"width": 1440, "height": 980}, locale="zh-CN")
        page = await ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        # 首页
        await page.goto(BASE + "/", wait_until="networkidle")
        await page.wait_for_timeout(1200)
        await page.screenshot(path=os.path.join(OUT, "app_home.png"), full_page=True)
        log("首页渲染", await page.locator("h1.display").count() == 1)

        # 登录
        await page.goto(BASE + "/login", wait_until="networkidle")
        await page.fill("#username", "remind")
        await page.fill("#password", "123456")
        await page.click('button[type="submit"]')
        try:
            await page.wait_for_url("**/chat", timeout=10000)
            log("登录跳转对话页", True, page.url)
        except Exception:
            log("登录跳转对话页", False, page.url)
        await page.wait_for_timeout(2000)
        await page.screenshot(path=os.path.join(OUT, "app_chat.png"))

        # 发送消息，等待模型流式返回
        await page.fill(".composer input", "上海有哪些我能报的岗位？")
        await page.click(".composer .send")
        await page.wait_for_timeout(9000)
        await page.screenshot(path=os.path.join(OUT, "app_chat_reply.png"))
        msg_count = await page.locator(".messages .msg").count()
        job_count = await page.locator(".messages .job-card").count()
        log("对话产生回复", msg_count >= 3, f"消息 {msg_count} 条")
        log("对话返回岗位卡", job_count >= 1, f"岗位卡 {job_count} 张")

        # 岗位列表
        await page.goto(BASE + "/jobs", wait_until="networkidle")
        await page.wait_for_timeout(1200)
        await page.screenshot(path=os.path.join(OUT, "app_jobs.png"), full_page=True)
        cards = await page.locator(".job-grid .job-card").count()
        log("岗位列表渲染", cards >= 1, f"{cards} 张")

        # 岗位详情
        await page.goto(BASE + "/jobs/2", wait_until="networkidle")
        await page.wait_for_timeout(1200)
        await page.screenshot(path=os.path.join(OUT, "app_job_detail.png"), full_page=True)
        stamp = await page.locator(".aside-card .stamp").count()
        log("详情页判定印章", stamp == 1)

        # 简历页
        await page.goto(BASE + "/resume", wait_until="networkidle")
        await page.wait_for_timeout(1800)
        await page.screenshot(path=os.path.join(OUT, "app_resume.png"), full_page=True)
        rows = await page.locator(".parse-row").count()
        log("简历解析字段渲染", rows >= 5, f"{rows} 行")

        # 保存登录态，移动端复用
        await ctx.storage_state(path=os.path.join(OUT, "app_state.json"))

        if errors:
            print("== 控制台错误 ==")
            for e in errors[:10]:
                print("  ", e[:300])
            log("无控制台错误", False)
        else:
            log("无控制台错误", True)

        await ctx.close()

        # 移动端
        mobile = await browser.new_context(
            viewport={"width": 390, "height": 844},
            locale="zh-CN",
            is_mobile=True,
            storage_state=os.path.join(OUT, "app_state.json"),
        )
        mp = await mobile.new_page()
        await mp.goto(BASE + "/chat", wait_until="networkidle")
        await mp.wait_for_timeout(1800)
        await mp.screenshot(path=os.path.join(OUT, "app_m_chat.png"))
        await mp.goto(BASE + "/jobs", wait_until="networkidle")
        await mp.wait_for_timeout(1500)
        await mp.screenshot(path=os.path.join(OUT, "app_m_jobs.png"), full_page=True)
        log("移动端截图完成", True)
        await mobile.close()

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
