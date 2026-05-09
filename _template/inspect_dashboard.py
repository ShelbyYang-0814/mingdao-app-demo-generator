#!/usr/bin/env python3
"""
驾驶舱页面结构探查工具
用途：录制前分析驾驶舱页面的图表元素，确定统计图的位置和类型。
用法：先修改下方 APP_ID 和 dashboard_url，然后运行。
"""
import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from playwright.async_api import async_playwright

# ══════ 修改这里 ══════
APP_ID = "your_app_id"
DASHBOARD_URL = "https://www.mingdao.com/app/{APP_ID}/section_id/item_id"
# ═════════════════════

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=['--window-size=1920,1080'])
        ctx = await browser.new_context(viewport={'width': 1920, 'height': 1080}, locale='zh-CN')
        page = await ctx.new_page()
        await page.goto('https://www.mingdao.com/login', wait_until='domcontentloaded', timeout=15000)
        await page.wait_for_timeout(2000)
        # 一次性使用，用完清除
        # await page.fill('#txtMobilePhone', 'your_phone')
        # await page.fill('input.passwordIcon', 'your_password')
        # await page.click('span.btnForLogin')
        for i in range(20):
            await page.wait_for_timeout(1000)
            if 'login' not in page.url:
                print('LOGIN_OK', flush=True); break

        await page.goto(DASHBOARD_URL, wait_until='domcontentloaded', timeout=15000)
        await page.wait_for_timeout(6000)

        raw = await page.evaluate('''() => {
            var out = [];
            var candidates = [];
            var all = document.querySelectorAll("*");
            for(var i=0;i<all.length;i++) {
                var el = all[i];
                if(el.offsetParent === null) continue;
                var tag = el.tagName.toLowerCase();
                var cls = (el.className || "").toString().toLowerCase();
                var r = el.getBoundingClientRect();
                var area = r.width * r.height;
                if(area < 5000) continue;
                var isChart = cls.indexOf("chart") >= 0 || cls.indexOf("g2") >= 0 || cls.indexOf("statistic") >= 0;
                var isCanvas = tag === "canvas";
                var isSvg = tag === "svg" && r.width > 50 && r.height > 50;
                if(isCanvas || isSvg || isChart) {
                    candidates.push({
                        tag: tag,
                        cls: (el.className || "").toString().slice(0,80),
                        x: r.left, y: r.top, w: r.width, h: r.height,
                        area: area,
                        type: isCanvas ? "canvas" : (isSvg ? "svg" : "chart-div")
                    });
                }
            }
            candidates.sort(function(a,b){return b.area - a.area;});
            out.push("=== Chart-like elements (by area) ===");
            for(var i=0;i<candidates.length;i++) {
                var c = candidates[i];
                out.push("  #"+i+" ["+c.type+"] "+c.tag+" at ("+c.x.toFixed(0)+","+c.y.toFixed(0)+") "+c.w.toFixed(0)+"x"+c.h.toFixed(0)+" area="+(c.area/10000).toFixed(1)+"万");
                out.push("       cls="+c.cls);
            }
            out.push("\\n  Viewport: "+window.innerWidth+"x"+window.innerHeight);
            return out.join("\\n");
        }''')
        print(raw, flush=True)
        await browser.close()

asyncio.run(main())
