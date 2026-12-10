"""原型交互功能测试 + 移动端截图。"""
import asyncio
import os
import sys

from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8123"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_diag")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PASS, FAIL = "PASS", "FAIL"


def report(name, ok, detail=""):
    print(f"[{PASS if ok else FAIL}] {name} {detail}")


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(viewport={"width": 1440, "height": 980}, locale="zh-CN")
        page = await ctx.new_page()

        # 1) 登录 -> 跳转对话页
        await page.goto(BASE + "/login.html", wait_until="networkidle")
        await page.fill("#username", "remind")
        await page.fill("#password", "123456")
        await page.click("[data-auth-submit]")
        try:
            await page.wait_for_url("**/chat.html", timeout=5000)
            report("登录跳转", True, page.url)
        except Exception:
            report("登录跳转", False, page.url)

        # 2) 对话发送 -> 出现新回复与岗位卡
        await page.goto(BASE + "/chat.html", wait_until="networkidle")
        await page.wait_for_timeout(1800)
        before = await page.locator(".msg").count()
        await page.fill("#chatInput", "上海有哪些我能报的岗位？")
        await page.click("#chatSend")
        await page.wait_for_timeout(4500)
        after = await page.locator(".msg").count()
        jobs = await page.locator(".msg-job").count()
        report("对话发送新增消息", after > before, f"{before} -> {after}")
        report("对话返回岗位卡", jobs >= 2, f"{jobs} 张")

        # 3) 岗位筛选与搜索
        await page.goto(BASE + "/jobs.html", wait_until="networkidle")
        await page.wait_for_timeout(1200)
        await page.click('[data-filter="eligible"]')
        visible = await page.evaluate(
            "[...document.querySelectorAll('[data-job]')].filter(e => e.style.display !== 'none').length"
        )
        report("筛选可报名", visible == 1, f"可见 {visible}")

        await page.click('[data-filter="all"]')
        await page.fill("[data-search]", "法务")
        await page.wait_for_timeout(300)
        visible = await page.evaluate(
            "[...document.querySelectorAll('[data-job]')].filter(e => e.style.display !== 'none').length"
        )
        report("搜索“法务”", visible == 1, f"可见 {visible}")

        # 4) 简历字段 -> 高亮原文
        await page.goto(BASE + "/resume.html", wait_until="networkidle")
        await page.wait_for_timeout(1500)
        await page.click('.parse-row[data-key="major"]')
        active = await page.evaluate(
            "document.querySelector('.hl[data-key=\"major\"]').classList.contains('active')"
        )
        report("简历字段联动高亮", bool(active))

        # 5) 详情页判定印章
        await page.goto(BASE + "/job-detail.html", wait_until="networkidle")
        stamp = await page.locator(".aside-card .stamp").inner_text()
        report("详情页判定印章", "可报名" in stamp, stamp)

        # 6) 移动端截图
        mobile = await browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN", is_mobile=True)
        for name, path, full in [
            ("m_index", "/index.html", True),
            ("m_chat", "/chat.html", False),
            ("m_jobs", "/jobs.html", True),
            ("m_login", "/login.html", False),
        ]:
            mp = await mobile.new_page()
            await mp.goto(BASE + path, wait_until="networkidle")
            await mp.wait_for_timeout(1600)
            await mp.screenshot(path=os.path.join(OUT, f"shot_{name}.png"), full_page=full)
            print(f"[SHOT] {name}")
            await mp.close()
        await mobile.close()

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
