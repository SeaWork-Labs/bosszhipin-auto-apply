"""
Boss直聘 Playwright 单条投递测试 v2

核心修复：导航后用 page.wait_for_function 等待 DOM 稳定，
而不是直接 evaluate（会被导航中断执行上下文）
"""
import time
import random
import urllib.parse
from playwright.sync_api import sync_playwright

CDP_URL = "http://127.0.0.1:9223"
CITY_CODE = "101280600"
GREETING = "您好，我对这个岗位很感兴趣。我从事Java/大数据开发多年，有扎实的实战经验，希望能有机会进一步沟通！"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")


def human_delay(base=2, jitter=2):
    time.sleep(base + random.uniform(0, jitter))


def safe_evaluate(page, expr, timeout=15):
    """带重试的evaluate，防止执行上下文被导航中断"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            return page.evaluate(expr)
        except Exception:
            time.sleep(1)
    return None


def wait_for_cards(page, timeout=30):
    """等待职位卡片出现"""
    try:
        page.wait_for_function(
            "() => document.querySelectorAll('.job-card-box').length > 0",
            timeout=timeout * 1000
        )
        return True
    except Exception:
        return False


def main():
    print("=" * 60)
    print("Boss直聘 Playwright 单条投递测试 v2")
    print("=" * 60)

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(CDP_URL)
        context = browser.contexts[0]

        # 找 zhipin 页面
        page = None
        for pg in context.pages:
            try:
                u = pg.url
                log(f"  page: {u[:80]}")
                if "zhipin.com" in u:
                    page = pg
                    break
            except Exception:
                pass
        if not page:
            page = context.new_page()
            log("  (created new page)")

        log(f"Using page: {page.url[:80]}")

        # Step 1: 搜索一个关键词
        kw = "Java开发"
        enc = urllib.parse.quote(kw)
        url = f"https://www.zhipin.com/web/geek/jobs?query={enc}&city={CITY_CODE}"
        log(f"Step 1: 导航到搜索页 '{kw}'")

        # 用 goto + wait_until="commit"（不等整个页面加载完）
        try:
            page.goto(url, wait_until="commit", timeout=15000)
        except Exception as e:
            log(f"  goto(commit) warning: {e}")

        # 等卡片出现
        log("  等待卡片渲染...")
        if not wait_for_cards(page, 25):
            log("  ❌ 卡片未渲染")
            page.screenshot(path="D:/GitHub/hermescn/skills/bosszhipin-auto-apply/data/no_cards.png")
            return

        log("  ✅ 卡片已渲染")

        # Step 2: 提取职位
        jobs = safe_evaluate(page, """() => {
            var r = [];
            var cards = document.querySelectorAll('.job-card-box');
            cards.forEach(function(c, i) {
                if (i >= 10) return;
                var link = c.querySelector('a[href*="/job_detail/"]');
                var jobId = '';
                if (link) {
                    var m = link.href.match(/job_detail\\/([^?\\.]+)/);
                    if (m) jobId = m[1];
                }
                var posEl = c.querySelector('.job-name');
                var salEl = c.querySelector('.job-salary');
                var coEl = c.querySelector('.boss-name');
                var hhImg = c.querySelector('img.job-tag-icon[alt="猎头"]');
                r.push({
                    idx: i, jobId: jobId,
                    position: posEl ? posEl.textContent.trim() : '',
                    salary: salEl ? salEl.textContent.trim() : '',
                    company: coEl ? coEl.textContent.trim() : '',
                    isHeadhunter: hhImg ? true : false
                });
            });
            return r;
        }""")

        log(f"Step 2: 提取到 {len(jobs) if jobs else 0} 个职位")
        if not jobs:
            log("  没有职位数据")
            return

        # 选第一个非猎头、有jobId的职位
        target = None
        for j in jobs:
            if not j["isHeadhunter"] and j["jobId"]:
                target = j
                break
        if not target:
            log("  没有合适的职位（全是猎头或无ID）")
            for j in jobs[:5]:
                log(f"    [{j['idx']}] hh={j['isHeadhunter']} id={j['jobId'][:20]} {j['position'][:30]}")
            return

        log(f"  目标: [{target['idx']}] {target['position']} | {target['company']}")
        log(f"  jobId: {target['jobId']}")

        # Step 3: 点击职位卡片（展开右侧详情面板）
        job_id = target["jobId"]
        log(f"Step 3: 点击职位卡片")
        try:
            # 在Boss直聘列表页，点击卡片会在右侧展开详情面板，而不是跳转
            card = page.locator(f'a[href*="/job_detail/{job_id}"]').first
            card.wait_for(state="visible", timeout=5000)
            card.click(timeout=8000)
            log("  ✅ 卡片点击成功")
        except Exception as e:
            log(f"  ⚠️ 卡片点击失败: {e}")
        human_delay(3, 2)

        # Step 4: 找"立即沟通"按钮
        log("Step 4: 寻找沟通按钮")
        page.screenshot(path="D:/GitHub/hermescn/skills/bosszhipin-auto-apply/data/before_chat_btn.png")

        btn_clicked = False

        # 方案A: 详情面板里的 .op-btn-chat 或 .btn-startchat
        for selector in [".op-btn-chat:not(.is-disabled)", "a.btn.btn-startchat", ".btn-startchat"]:
            try:
                btn = page.locator(selector).first
                if btn.is_visible():
                    btn_text = btn.text_content(timeout=2000)
                    log(f"  找到 '{selector}': text='{btn_text.strip()[:20]}'")
                    btn.click(timeout=8000)
                    btn_clicked = True
                    log(f"  ✅ {selector} 点击成功")
                    break
            except Exception as e:
                log(f"  {selector}: {e}")

        # 方案B: 文字匹配
        if not btn_clicked:
            for text in ["立即沟通", "继续沟通"]:
                try:
                    btn = page.locator(f'text="{text}"').first
                    btn.wait_for(state="visible", timeout=3000)
                    btn.click(timeout=8000)
                    btn_clicked = True
                    log(f"  ✅ text='{text}' 点击成功")
                    break
                except Exception:
                    pass

        if not btn_clicked:
            log("  ❌ 找不到任何沟通按钮")
            # 调试：打印所有可点击元素
            all_clickable = safe_evaluate(page, """() => {
                var r = [];
                document.querySelectorAll('a,button,div[class*="btn"],div[class*="chat"]').forEach(function(el){
                    var t = el.textContent.trim();
                    if (t && t.length < 30 && el.offsetParent !== null) {
                        r.push(el.tagName + '.' + el.className.substring(0,30) + ' = "' + t + '"');
                    }
                });
                return r.slice(0, 20);
            }""")
            if all_clickable:
                log("  页面可见按钮:")
                for b in all_clickable:
                    log(f"    {b}")
            return

        # Step 5: 等弹窗
        human_delay(3, 2)
        log("Step 5: 检查弹窗 .greet-boss-dialog")
        dialog_text = safe_evaluate(page, """() => {
            var d = document.querySelector('.greet-boss-dialog');
            return d ? d.textContent.trim().substring(0, 200) : '';
        }""", timeout=5)
        if dialog_text:
            log(f"  弹窗: {dialog_text[:80]}")
            page.screenshot(path="D:/GitHub/hermescn/skills/bosszhipin-auto-apply/data/dialog.png")

            # 点"继续沟通"
            log("Step 6: 点击'继续沟通'")
            for sel in [".sure-btn", 'text="继续沟通"']:
                try:
                    btn = page.locator(sel).first
                    btn.wait_for(state="visible", timeout=3000)
                    btn.click(timeout=8000)
                    log(f"  ✅ {sel} 点击成功")
                    break
                except Exception as e:
                    log(f"  {sel}: {e}")
        else:
            log("  无弹窗（可能已沟通过）")

        human_delay(4, 2)

        # Step 7: 验证是否到聊天页
        try:
            page.wait_for_url("**/web/geek/chat**", timeout=10000)
            log(f"Step 7: ✅ 已到聊天页: {page.url[:60]}")
        except Exception:
            current = page.url
            log(f"Step 7: 当前URL: {current[:80]}")
            if "/web/geek/chat" not in current:
                log("  ❌ 未跳转到聊天页")
                page.screenshot(path="D:/GitHub/hermescn/skills/bosszhipin-auto-apply/data/no_redirect.png")
                return

        page.screenshot(path="D:/GitHub/hermescn/skills/bosszhipin-auto-apply/data/chat_page.png")

        # Step 8: 输入招呼语
        log("Step 8: 输入招呼语")
        input_ok = False

        # 等输入框出现
        try:
            ce = page.locator(".chat-input[contenteditable=true]").first
            ce.wait_for(state="visible", timeout=8000)
            ce.click()
            human_delay(0.5)
            ce.fill("")
            ce.type(GREETING, delay=30)
            input_ok = True
            log("  ✅ chat-input 输入成功")
        except Exception as e:
            log(f"  chat-input 失败: {e}")

        if not input_ok:
            try:
                ta = page.locator("textarea").first
                ta.wait_for(state="visible", timeout=3000)
                ta.fill(GREETING)
                input_ok = True
                log("  ✅ textarea 输入成功")
            except Exception as e:
                log(f"  ❌ textarea 也失败: {e}")

        if not input_ok:
            page.screenshot(path="D:/GitHub/hermescn/skills/bosszhipin-auto-apply/data/input_fail.png")
            return

        human_delay(1, 1)

        # Step 9: 点发送
        log("Step 9: 点击发送")
        sent = False
        for sel in ["button.btn-send", 'button:has-text("发送")']:
            try:
                btn = page.locator(sel).first
                btn.wait_for(state="visible", timeout=5000)
                btn.click(timeout=8000)
                sent = True
                log(f"  ✅ {sel} 发送成功")
                break
            except Exception as e:
                log(f"  {sel}: {e}")

        if not sent:
            log("  ❌ 发送按钮未找到")

        human_delay(2, 1)

        # Step 10: 验证
        log("Step 10: 验证发送结果")
        page.screenshot(path="D:/GitHub/hermescn/skills/bosszhipin-auto-apply/data/after_send.png")
        msg_count = safe_evaluate(page, """() => {
            return document.querySelectorAll('.message-content, .item-content, .chat-message, .msg-text').length;
        }""", timeout=5)
        log(f"  聊天消息数: {msg_count}")

        log("\n" + "=" * 60)
        log("测试完成！请检查 Boss直聘聊天列表确认消息是否发出")
        log("=" * 60)


if __name__ == "__main__":
    main()
