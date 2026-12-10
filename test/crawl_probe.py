"""职点迷津公开岗位可获取性探测（只读诊断）。

用 Playwright 以真人浏览器方式打开公开页面，记录站点自身发起的 XHR/fetch，
判断：未登录能拿到多少岗位、列表数据字段、详情页是否被登录拦截，
以及登录页是否有开通账号的联系方式。
"""
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

BASE = "https://www.zhidianmijin.com.cn"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


async def main() -> None:
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(
            user_agent=UA, locale="zh-CN", viewport={"width": 1440, "height": 900}
        )
        page = await ctx.new_page()

        net_log: list[tuple[str, str, int, str]] = []
        json_bodies: dict[str, object] = {}

        async def on_response(resp):
            req = resp.request
            if req.resource_type in ("xhr", "fetch") or "/api/" in resp.url:
                net_log.append((req.method, req.resource_type, resp.status, resp.url))
                ctype = resp.headers.get("content-type", "")
                if "json" in ctype and resp.status == 200:
                    try:
                        json_bodies[resp.url] = await resp.json()
                    except Exception:
                        pass

        page.on("response", lambda r: asyncio.create_task(on_response(r)))

        print("[1] 打开公开岗位列表 /jobs ...")
        resp = await page.goto(BASE + "/jobs", wait_until="networkidle", timeout=90000)
        print("    状态码:", resp.status if resp else None)
        await page.wait_for_timeout(3000)

        links = await page.eval_on_selector_all(
            'a[href^="/jobs/"]',
            "els => [...new Set(els.map(e => e.getAttribute('href')))]",
        )
        print("    岗位链接数:", len(links))

        # 岗位卡片（取链接父容器文本，通常含公司/地点/学历/截止等）
        cards = await page.eval_on_selector_all(
            'a[href^="/jobs/"]',
            "els => els.slice(0, 5).map(e => (e.closest('li,article,div')||e.parentElement).innerText)",
        )
        for i, text in enumerate(cards, 1):
            print(f"    卡片{i}: {text[:220]!r}")

        html = await page.content()
        with open(os.path.join(OUT_DIR, "jobs_rendered.html"), "w", encoding="utf-8") as f:
            f.write(html)
        print("    渲染后 HTML 大小:", len(html))

        for i, (url, body) in enumerate(json_bodies.items(), 1):
            path = os.path.join(OUT_DIR, f"api_sample_{i}.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(body, f, ensure_ascii=False, indent=2)
            print(f"[2] JSON 响应已保存 {os.path.basename(path)}  <- {url[:140]}")
            if isinstance(body, dict):
                print("    顶层字段:", list(body.keys())[:20])
                data = body.get("data") or body.get("items") or body.get("list")
                if isinstance(data, list) and data and isinstance(data[0], dict):
                    print("    单条字段:", list(data[0].keys())[:30])
                    print("    单条样例:", json.dumps(data[0], ensure_ascii=False)[:500])

        if links:
            detail_url = BASE + links[0]
            print(f"[3] 试访问详情页 {links[0].split('?')[0]} ...")
            r2 = await page.goto(detail_url, wait_until="domcontentloaded", timeout=90000)
            print("    最终 URL:", page.url[:200])
            print("    状态码:", r2.status if r2 else None)
            print("    是否被登录拦截:", "/sign-in" in page.url)

        print("[4] XHR/fetch 请求记录:")
        for method, rtype, status, url in net_log[:40]:
            print(f"    {method} {rtype} {status} {url[:170]}")

        # 登录页：找开通账号/联系方式
        print("[5] 分析登录页的联系方式 ...")
        await page.goto(BASE + "/sign-in", wait_until="networkidle", timeout=90000)
        await page.wait_for_timeout(2000)
        text = await page.inner_text("body")
        with open(os.path.join(OUT_DIR, "signin_text.txt"), "w", encoding="utf-8") as f:
            f.write(text)
        for kw in ("开通", "联系", "微信", "电话", "邮箱", "管理员"):
            for line in text.splitlines():
                if kw in line:
                    print(f"    [{kw}] {line.strip()[:160]}")

        await browser.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:  # noqa: BLE001
        print("探测失败:", type(exc).__name__, exc)
        sys.exit(1)
