# Vue/React SPA 按钮/卡片点击技术

> 2026-08-06 实战发现。适用于所有Vue/React单页应用的CDP自动化，不限于Boss直聘。

## 核心问题：CDP坐标点击 vs JS element.click()

现代SPA框架（Vue、React）的事件绑定方式与原生DOM不同：

| 点击方式 | 触发的事件 | Vue @click | React onClick |
|----------|-----------|------------|---------------|
| CDP `Input.dispatchMouseEvent` (mousedown→mouseup) | mousedown, mouseup, click(原生) | ❌ **不触发** | ❌ **不触发** |
| JS `element.click()` | click (合成) | ✅ **触发** | ✅ **触发** |
| JS `element.dispatchEvent(new MouseEvent('click', {bubbles:true}))` | click (合成) | ✅ **触发** | ✅ **触发** |

**根因**：Vue的 `@click` / React的 `onClick` 是通过事件委托（event delegation）在组件层监听的。CDP的 `Input.dispatchMouseEvent` 虽然在原生DOM层面产生了click事件，但Vue/React的合成事件系统(SyntheticEvent)可能不捕获它，或者事件冒泡路径在框架的虚拟DOM层被拦截。而 `element.click()` 直接在目标元素上触发一个标准的click事件，能正确冒泡到框架的事件监听器。

## Boss直聘具体表现

### 症状：stale panel + no_dialog

```
点击卡片A → 详情面板显示职位A ✅
点击卡片B → 详情面板仍显示职位A ❌ (stale panel)
点击"立即沟通" → 弹窗不出现 → no_dialog ❌
```

### 诊断方法

```javascript
// 验证面板是否切换：读取当前面板职位名
var posEl = document.querySelector('.job-detail-header .job-name');
console.log(posEl ? posEl.textContent : 'NOT FOUND');
// 如果点击B后面板仍显示A的职位名 = stale panel
```

### 修复：全部改用JS element.click()

```python
# ❌ 错误：CDP坐标点击（不触发Vue事件）
cdp.send("Input.dispatchMouseEvent", {
    "type": "mousePressed", "x": cx, "y": cy, "button": "left", "clickCount": 1
})

# ✅ 正确：JS element.click()
js = """
(function(){
    var link = document.querySelector('a[href*="/job_detail/JOBID"]');
    var card = link.closest('.job-card-box');
    if (card) { card.click(); return 'card-clicked'; }
    link.click(); return 'link-clicked';
})()
"""
cdp.eval(js)
```

## Boss直聘详情面板DOM选择器（2026-08实测）

```
职位名：.job-detail-header .job-name  （或 .job-detail-info .job-name）
公司名：.boss-info-attr               （格式："公司名 · 部门"，split('·')[0]）
Boss姓名：.job-detail-body .name h2   （如"刘先生"，注意不是职位名！）
详情容器：.job-detail-body / .job-detail-header
```

**关键陷阱**：`.job-detail-body .name` 是Boss/HR的姓名（如"刘先生"），不是职位名！职位名在 `.job-detail-header .job-name`。列表卡片上的 `.company-name a, .boss-name` 选择器，`.boss-name` 是HR姓名不是公司名。

## 通用规则

1. **Vue/React SPA的按钮点击，优先用 `element.click()`**，CDP坐标点击作为fallback
2. **卡片切换类操作（展开详情、切换tab），必须用 `element.click()`** — 这类操作完全依赖框架事件
3. **传统表单提交按钮，CDP坐标点击可能也能工作** — 但不可靠，优先JS click
4. **弹窗确认按钮（如"继续沟通"），用JS click** — Vue modal组件监听click事件
5. **输入框聚焦，仍用CDP坐标点击** — contenteditable/textarea需要真实焦点才能insertText

## 验证面板切换的方法

点击卡片后，读取面板内容确认已切换到当前job：

```python
def verify_panel_switched(cdp, expected_pos):
    """验证详情面板职位名与期望一致"""
    panel_pos = cdp.eval("""(function(){
        var el = document.querySelector('.job-detail-header .job-name');
        return el ? el.textContent.trim() : '';
    })()""")
    key = expected_pos[:8].strip()
    return key in (panel_pos or "")
```
