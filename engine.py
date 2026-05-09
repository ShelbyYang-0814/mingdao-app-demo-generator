#!/usr/bin/env python3
"""
明道云 Demo 录制引擎
存放所有通用录制逻辑，各应用通过入口脚本调用 run(config)。
"""
import asyncio
import time
import subprocess
import os
import json
import sys
from pathlib import Path
from playwright.async_api import async_playwright

config_singleton = None


async def click_by_text(page, target_text, timeout_ms=10000):
    start = time.time()
    while (time.time() - start) * 1000 < timeout_ms:
        clicked = await page.evaluate("""(text) => {
            const cells = document.querySelectorAll('[class*="editableCellCon"]');
            for (const cell of cells) {
                if (cell.offsetParent !== null && (cell.textContent || '').trim().includes(text)) {
                    cell.scrollIntoView({block: 'center', behavior: 'instant'});
                    setTimeout(() => cell.click(), 100); return true;
                }
            }
            const tags = 'a, span, button, div, td, li, label, em, strong, p, h1, h2, h3, h4'.split(', ');
            for (const tag of tags) {
                const els = document.querySelectorAll(tag);
                for (const el of els) {
                    if (el.offsetParent === null) continue;
                    const t = (el.textContent || '').trim();
                    if (t.indexOf(text) !== -1 && t.length < 300) {
                        if (tag === 'td' || tag === 'div' || tag === 'span' || el.children.length <= 3) {
                            el.scrollIntoView({block: 'center', behavior: 'instant'});
                            setTimeout(() => el.click(), 100); return true;
                        }
                    }
                }
            }
            const rows = document.querySelectorAll('tr, [class*="row"][tabindex]');
            for (const row of rows) {
                if (row.offsetParent === null) continue;
                const txt = (row.textContent || '').trim();
                if (txt.includes(text) && txt.length < 300) {
                    row.scrollIntoView({block: 'center', behavior: 'instant'});
                    setTimeout(() => { row.click(); }, 100); return true;
                }
            }
            const walker = document.createTreeWalker(document.body, 4, null, false);
            let node;
            while (node = walker.nextNode()) {
                if (node.parentElement?.offsetParent === null) continue;
                const t = (node.textContent || '').trim();
                if (t.indexOf(text) !== -1 && t.length < 100) {
                    const p = node.parentElement;
                    if (p) { p.scrollIntoView({block: 'center', behavior: 'instant'});
                    setTimeout(() => p.click(), 100); return true; }
                }
            }
            return false;
        }""", target_text)
        if clicked: return True
        await asyncio.sleep(0.5)
    return False


async def gen_tts_all(narrations, out_dir):
    print("=== Step 1: Generating TTS ===")
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(exist_ok=True)
    durations = []
    for i, text in enumerate(narrations):
        out_path = audio_dir / f"s{i:02d}.mp3"
        for attempt in range(3):
            try:
                proc = await asyncio.create_subprocess_exec(
                    "python3", "-m", "edge_tts", "--voice", "zh-CN-XiaoxiaoNeural",
                    "--text", text, "--write-media", str(out_path),
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                await proc.wait()
                if out_path.stat().st_size > 0: break
            except Exception as e:
                print(f"  TTS #{i} attempt {attempt+1} failed: {e}")
                await asyncio.sleep(2)
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "json", str(out_path)], capture_output=True, text=True)
        try: dur = float(json.loads(result.stdout)["format"]["duration"])
        except: dur = len(text) / 4
        durations.append(dur)
        print(f"  [{i:02d}] {dur:.1f}s — {text[:40]}...")
    return durations


async def do_login_setup(context, base_url):
    print("\n=== Login setup ===")
    page = await context.new_page()
    await page.goto(f"{base_url}/login", wait_until="domcontentloaded", timeout=15000)
    await page.wait_for_timeout(2000)
    # 从 config 读取凭证
    phone = getattr(config_singleton, "LOGIN_PHONE", "")
    pwd = getattr(config_singleton, "LOGIN_PASSWORD", "")
    print("  📞 自动填入手机号...")
    await page.fill("#txtMobilePhone", phone)
    await page.wait_for_timeout(300)
    print("  🔑 自动填入密码...")
    await page.fill("input.passwordIcon", pwd)
    await page.wait_for_timeout(300)
    print("  🖱️ 点击登录按钮...")
    await page.click('span.btnForLogin')
    print("  ⏳ 等待登录完成...")
    for i in range(15):
        await page.wait_for_timeout(1000)
        if "login" not in page.url and "passport" not in page.url:
            print("  ✅ 自动登录成功!"); break
    else:
        print("  ⚠️ 验证码触发，请手动完成（最长120秒）")
        for i in range(120):
            await page.wait_for_timeout(1000)
            if "login" not in page.url: break
            if i > 0 and i % 20 == 0: print(f"  ⏳ {i}s")
        else: print("  ❌ 超时"); await page.close(); return False
    await page.wait_for_timeout(2000)
    await page.close()
    print("  登录页已关闭，开始录屏")
    return True


async def record_with_clicks(durations, pages, narrations, steps, record_row_ids, context, out_dir, base_url):
    print("\n=== Recording ===")
    video_dir = out_dir / "raw"
    video_dir.mkdir(exist_ok=True)
    page = await context.new_page()
    timestamps = []
    ref_start = time.time()

    for step_idx, (nar_idx, page_key, action) in enumerate(steps):
        dur_needed = durations[nar_idx]
        seg_start = time.time() - ref_start
        parts = [f"nar#{nar_idx}"]
        if page_key: parts.append(f"nav:{page_key}")
        if action:
            val = action[1] if len(action) > 1 else ""
            parts.append(f"{action[0]}:{str(val)[:25]}" if val else f"{action[0]}")
        print(f"  Step {step_idx}: {' | '.join(parts)} — {dur_needed:.1f}s")

        if page_key:
            await page.goto(pages[page_key], wait_until="domcontentloaded", timeout=15000)
            try:
                await page.wait_for_selector(
                    '.content-area, [class*="worksheet"], [class*="dashboard"], '
                    '[class*="page-container"], .ant-layout-content, '
                    'canvas, svg, table, [class*="table"], [class*="grid"]',
                    timeout=8000, state="visible")
            except: await page.wait_for_timeout(2000)
            await page.wait_for_timeout(2000)
            seg_start = time.time() - ref_start

        if action:
            act_type, act_target = action
            if act_type == "record":
                print(f"    -> Clicking: {act_target}")
                clicked = False
                if act_target: clicked = await click_by_text(page, act_target)
                if clicked:
                    detail_open = await page.evaluate("""() => {
                        const p = document.querySelectorAll('.ant-modal-body, [class*="modal"], [class*="drawer"]');
                        for (const el of p) { if (el.offsetParent !== null && el.scrollHeight > 100) return true; }
                        return false;
                    }""")
                    if not detail_open:
                        print("       Detail NOT opened, trying rowId..."); clicked = False
                if not clicked:
                    rid = record_row_ids.get(act_target, "")
                    print(f"       rowId fallback ({rid[:12]}...)")
                    clicked = await page.evaluate("""(rid) => {
                        if (rid) {
                            const tr = document.querySelectorAll('[class*="' + rid + '"]');
                            for (const r of tr) {
                                if (r.offsetParent !== null) {
                                    const c = r.querySelector('td, [class*="cell"], [class*="editableCellCon"]');
                                    if (c) { c.click(); return true; } r.click(); return true;
                                }
                            }
                        }
                        const rows = document.querySelectorAll('[class*="row-id-"]');
                        for (const r of rows) {
                            if (r.offsetParent !== null) {
                                const c = r.querySelector('td, [class*="cell"], [class*="editableCellCon"]');
                                if (c) { c.click(); return true; } r.click(); return true;
                            }
                        }
                        const all = document.querySelectorAll('td, div[onclick], [class*="row"]');
                        for (const el of all) { if (el.offsetParent !== null && el.textContent.trim()) { el.click(); return true; } }
                        return false;
                    }""", rid)
                print("       OK" if clicked else "       WARNING: could not click")
                await page.wait_for_timeout(5000)
                scroll_found = await page.evaluate("""() => {
                    let best = null, ba = 0;
                    for (const el of document.querySelectorAll('*')) {
                        if (el.offsetParent === null) continue;
                        const r = el.getBoundingClientRect(), a = r.width * r.height;
                        if (a < 20000) continue;
                        if (el.scrollHeight > el.clientHeight + 5 && a > ba) { best = el; ba = a; }
                    }
                    if (!best) return false;
                    best.scrollTo({top: best.scrollHeight, behavior: 'smooth'}); return true;
                }""")
                if scroll_found:
                    print("       Scroll to bottom"); await page.wait_for_timeout(3500)
                    await page.evaluate("""() => {
                        let best = null, ba = 0;
                        for (const el of document.querySelectorAll('*')) {
                            if (el.offsetParent === null) continue;
                            const r = el.getBoundingClientRect(), a = r.width * r.height;
                            if (a < 20000) continue;
                            if (el.scrollHeight > el.clientHeight + 5 && a > ba) { best = el; ba = a; }
                        }
                        if (best) best.scrollTo({top: best.scrollHeight, behavior: 'smooth'});
                    }""")
                    await page.wait_for_timeout(3500)
                    print("       Staying at bottom")
                else: print("       WARNING: no scrollable container")

            elif act_type == "chart":
                print("    -> Chart interaction")
                await page.wait_for_timeout(min(int(dur_needed * 250), 6000))
                cf = await page.evaluate("""() => {
                    for (const sel of ['[class*="chartWrapper"] canvas','[class*="chart"] canvas','canvas']) {
                        for (const el of document.querySelectorAll(sel)) {
                            if (el.offsetParent === null) continue;
                            const r = el.getBoundingClientRect();
                            if (r.width > 100 && r.height > 80 && r.left > 250)
                                return {x: r.left+r.width*0.5, y: r.top+r.height*0.45, top: r.top};
                        }
                    }
                    return {found: false};
                }""")
                if cf.get('found') == False and cf.get('type') != 'canvas':
                    print("       No chart found")
                else:
                    print("       Phase 1: Click chart")
                    await page.mouse.move(cf['x'], cf['y'])
                    await page.wait_for_timeout(200)
                    await page.mouse.down()
                    await page.wait_for_timeout(100)
                    await page.mouse.up()
                    await page.wait_for_timeout(1500)
                    drill = await page.evaluate("""() => {
                        for (const s of '.ant-modal,[class*="modal"],[class*="drawer"]'.split(','))
                            for (const m of document.querySelectorAll(s)) if (m.offsetParent !== null) return true;
                        return false;
                    }""")
                    if drill:
                        print("       ✅ Drill-down!"); await page.wait_for_timeout(3000)
                    else:
                        print("       Phase 2: Hover toolbar + search '查看原始数据'")
                        for _ in range(3):
                            await page.mouse.move(cf['x'], cf['top']+30)
                            await page.wait_for_timeout(300)
                        await page.wait_for_timeout(2000)
                        vd = False
                        try:
                            v = page.locator('text=查看原始数据').or_(page.locator('text=查看数据')).or_(page.locator('text=原始数据')).first
                            if await v.count() > 0: await v.click(timeout=3000); vd = True; print("       ✅ Found")
                        except: pass
                        if not vd:
                            vd = await page.evaluate("""() => {
                                for (const kw of ['查看原始数据','查看数据','原始数据','查看详情','数据详情','source data'])
                                    for (const el of document.querySelectorAll('span,a,button,div,li,i,em,[class*="btn"],[class*="toolbar"]'))
                                        if (el.offsetParent && !(el.children.length>10) && (el.textContent||'').includes(kw)) { el.click(); return true; }
                                return false;
                            }""")
                            if vd: print("       ✅ Found via JS")
                        if vd:
                            print("       Popup showing")
                            await page.wait_for_timeout(5500)
                        else:
                            print("       Phase 3: No interaction, skip")

        elapsed = time.time() - ref_start - seg_start
        remaining = max(0, dur_needed - elapsed)
        if remaining > 0.3:
            print(f"       Remaining: {remaining:.1f}s (elapsed: {elapsed:.1f}s)")
            await page.wait_for_timeout(remaining * 1000)
        else:
            print(f"       No extra wait (elapsed: {elapsed:.1f}s)")

        seg_end = time.time() - ref_start
        timestamps.append({"nar_idx": nar_idx, "step_idx": step_idx, "page_key": page_key, "action": str(action), "start": seg_start, "end": seg_end})

    vids = list(video_dir.glob("*.webm"))
    if vids: return str(sorted(vids, key=os.path.getmtime)[-1]), timestamps
    return None, timestamps


def compose_video(recording, timestamps, durations, narrations, out_dir):
    print("\n=== Composing ===")
    audio_dir = out_dir / "audio"
    clips_dir = out_dir / "clips"
    clips_dir.mkdir(exist_ok=True)
    clip_paths = []
    for ts in timestamps:
        ni, s, e = ts["nar_idx"], ts["start"], ts["end"]
        sd = e - s
        ap = audio_dir / f"s{ni:02d}.mp3"
        cp = clips_dir / f"clip_{ts['step_idx']:02d}.mp4"
        r = subprocess.run(["ffmpeg","-y","-ss",f"{s:.2f}","-i",recording,"-i",str(ap),"-t",f"{sd:.2f}",
            "-c:v","libx264","-preset","medium","-crf","23","-c:a","aac","-b:a","192k",
            "-map","0:v:0","-map","1:a:0",str(cp)], capture_output=True, text=True)
        if r.returncode != 0: print(f"  ❌ Clip {ni}: failed"); continue
        clip_paths.append(f"file '{cp.absolute()}'")
        print(f"  Clip {ni:02d}: {sd:.1f}s {cp.stat().st_size//1024}KB")

    concat_txt = clips_dir / "concat.txt"
    concat_txt.write_text("\n".join(clip_paths) + "\n")
    no_bgm = out_dir / "temp_no_bgm.mp4"
    subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat_txt),"-c","copy",str(no_bgm)], capture_output=True)

    bg = "/tmp/bg_music.mp3"
    # 优先用 config 指定的 BGM，其次默认 SoundHelix
    custom_bg = getattr(config_singleton, "BGM_PATH", "")
    if custom_bg and os.path.exists(custom_bg):
        bg = custom_bg
    if not os.path.exists(bg):
        subprocess.run(["curl","-sL","https://www.soundhelix.com/examples/mp3/SoundHelix-Song-3.mp3","-o",bg], capture_output=True)
    # 循环 BGM 匹配 TTS 长度
    bg_loop = out_dir / "bg_loop.mp3"
    subprocess.run(["ffmpeg","-y","-stream_loop","-1","-i",bg,"-t",f"{sum(durations):.2f}","-c","copy",str(bg_loop)], capture_output=True)
    
    # 拼接所有 TTS 音频
    cap = [f"file '{audio_dir / f's{i:02d}.mp3'}'" for i in range(len(narrations))]
    (audio_dir/"concat_audio.txt").write_text("\n".join(cap)+"\n")
    all_tts = audio_dir / "combined.mp3"
    subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(audio_dir/"concat_audio.txt"),"-c","copy",str(all_tts)], capture_output=True)
    
    bgm_vol = getattr(config_singleton, "BGM_VOLUME", 0.03)
    mixed = out_dir / "mixed.mp3"
    # 预放大 BGM（SoundHelix 电平极低，不放大听不到）
    subprocess.run(["ffmpeg","-y","-i",str(bg_loop),"-af","volume=4.0","-c:a","libmp3lame","-q:a","2",str(out_dir/"bg_preamp.mp3")], capture_output=True)
    subprocess.run(["ffmpeg","-y","-i",str(all_tts),"-i",str(out_dir/"bg_preamp.mp3"),"-filter_complex",f"[1:a]volume={bgm_vol}[bg];[0:a][bg]amix=inputs=2:duration=first:normalize=0[out]","-map","[out]","-ac","2",str(mixed)], capture_output=True)

    final = out_dir / "demo.mp4"
    subprocess.run(["ffmpeg","-y","-i",str(no_bgm),"-i",str(mixed),"-c:v","copy","-c:a","aac","-b:a","192k","-map","0:v:0","-map","1:a:0",str(final)], capture_output=True)

    print(f"\n✅ Final: {final}  大小: {final.stat().st_size//1024//1024}MB  时长: {sum(durations):.1f}s")
    return final


def run(config):
    """入口函数：传入 config 模块，执行全流程。"""
    global config_singleton
    config_singleton = config
    out_dir = config.OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    async def _main():
        durations = await gen_tts_all(config.NARRATIONS, out_dir)
        print(f"\nTTS 总时长: {sum(durations):.1f}s")
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=False, args=["--window-size=1920,1080"])
            context = await browser.new_context(
                viewport={"width": 1920, "height": 1080},
                record_video_dir=str(out_dir / "raw"),
                record_video_size={"width": 1920, "height": 1080})
            if not await do_login_setup(context, config.BASE_URL):
                await context.close(); await browser.close(); return
            recording, timestamps = await record_with_clicks(
                durations, config.PAGES, config.NARRATIONS, config.STEPS,
                config.RECORD_ROW_IDS, context, out_dir, config.BASE_URL)
            await context.close(); await browser.close()
        if recording:
            compose_video(recording, timestamps, durations, config.NARRATIONS, out_dir)

    asyncio.run(_main())
