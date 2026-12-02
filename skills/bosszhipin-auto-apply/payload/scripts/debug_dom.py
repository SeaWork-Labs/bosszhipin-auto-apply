"""调试Boss直聘页面DOM结构"""
import time
from playwright.sync_api import sync_playwright

CDP_URL = "http://127.0.0.1:9223"

def main():
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(CDP_URL)
        context = browser.contexts[0]

        page = None
        for pg in context.pages:
            try:
                if "zhipin.com" in pg.url:
                    page = pg
                    break
            except Exception:
                pass

        if not page:
            print("No zhipin page found")
            return

        print(f"URL: {page.url}")

        # 等一下让页面稳定
        time.sleep(3)

        # 1. 检查职位卡片
        card_info = page.evaluate("""() => {
            var cards = document.querySelectorAll('.job-card-box, .job-card-wrapper, li[class*="job"]');
            var r = {selectors: {}, sample: null};

            // 各种选择器
            ['.job-card-box', '.job-card-wrapper', 'li.job-card', '.search-job-result li', '.job-list li'].forEach(function(sel){
                var els = document.querySelectorAll(sel);
                if (els.length > 0) r.selectors[sel] = els.length;
            });

            // 第一个卡片的详情
            var firstCard = document.querySelector('.job-card-box');
            if (firstCard) {
                r.sample = {
                    html: firstCard.innerHTML.substring(0, 500),
                    classes: firstCard.className,
                    links: Array.from(firstCard.querySelectorAll('a')).map(function(a){
                        return {href: a.href.substring(0, 80), text: a.textContent.trim().substring(0, 30), classes: a.className};
                    })
                };
            }
            return r;
        }""")
        print("\n=== 卡片选择器命中 ===")
        for sel, cnt in card_info.get("selectors", {}).items():
            print(f"  {sel}: {cnt}")

        print("\n=== 第一个卡片详情 ===")
        if card_info.get("sample"):
            s = card_info["sample"]
            print(f"  classes: {s['classes']}")
            print(f"  links ({len(s['links'])}):")
            for l in s["links"]:
                print(f"    href={l['href']}")
                print(f"    text={l['text']}  class={l['classes']}")

        # 2. 检查"立即沟通"按钮
        btn_info = page.evaluate("""() => {
            var r = {byClass: {}, byText: []};
            ['.op-btn-chat', '.btn-startchat', '.btn-greet', '.start-chat', 'a[class*="chat"]', 'a[class*="greet"]'].forEach(function(sel){
                var els = document.querySelectorAll(sel);
                if (els.length > 0) {
                    r.byClass[sel] = [];
                    els.forEach(function(el, i){
                        if (i < 3) r.byClass[sel].push({
                            text: el.textContent.trim().substring(0, 20),
                            classes: el.className,
                            visible: el.offsetParent !== null
                        });
                    });
                }
            });
            // 文字匹配
            var all = document.querySelectorAll('a, button, div');
            all.forEach(function(el){
                var t = el.textContent.trim();
                if ((t === '立即沟通' || t === '继续沟通' || t === '发送简历') && el.offsetParent !== null) {
                    r.byText.push({tag: el.tagName, classes: el.className.substring(0, 40), text: t});
                }
            });
            return r;
        }""")
        print("\n=== 沟通按钮(class) ===")
        for sel, items in btn_info.get("byClass", {}).items():
            print(f"  {sel}: {len(items)} 个")
            for item in items:
                print(f"    text='{item['text']}' visible={item['visible']} class={item['classes'][:40]}")

        print("\n=== 沟通按钮(text) ===")
        for item in btn_info.get("byText", []):
            print(f"  <{item['tag']}> '{item['text']}' class={item['classes']}")

        # 3. 检查右侧详情面板
        detail_info = page.evaluate("""() => {
            var r = {};
            ['.job-detail', '.detail-box', '.job-detail-box', '.job-side-card', '.info-public'].forEach(function(sel){
                var el = document.querySelector(sel);
                if (el) r[sel] = {visible: el.offsetParent !== null, hasBtn: el.querySelectorAll('a,button').length};
            });
            return r;
        }""")
        print("\n=== 详情面板 ===")
        for sel, info in detail_info.items():
            print(f"  {sel}: visible={info['visible']} buttons={info['hasBtn']}")

        # 4. 截图保存
        page.screenshot(path="D:/GitHub/hermescn/skills/bosszhipin-auto-apply/data/dom_debug.png")
        print("\n截图已保存: dom_debug.png")

if __name__ == "__main__":
    main()
