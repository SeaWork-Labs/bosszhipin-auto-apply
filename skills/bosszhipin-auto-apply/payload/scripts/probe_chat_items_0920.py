# -*- coding: utf-8 -*-
"""probe_chat_items_0920.py — .user-list 内部结构探针：找 item 级选择器+解析格式"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_auto_apply_v17 import CDP

cdp = CDP()
# 已在聊天页，直接探（不重复导航）
js = r"""(function(){
    var ul = document.querySelector('.user-list');
    if (!ul) return 'NO .user-list';
    var out = {};
    // 递归找"重复结构层"：同一父下 ≥5 个同类子元素
    function scan(el, depth) {
        if (depth > 8) return null;
        var kids = el.children;
        for (var i=0; i<kids.length; i++) {
            var cls = (kids[i].className||'').toString();
            var sameClass = Array.prototype.filter.call(kids, function(k){
                return (k.className||'').toString() === cls && cls.length > 0;
            });
            if (sameClass.length >= 5) return {parent: el.tagName + '.' + (el.className||'').toString().split(' ').join('.'),
                                               itemClass: cls, count: sameClass.length};
        }
        for (var i=0; i<kids.length; i++) {
            var r = scan(kids[i], depth+1);
            if (r) return r;
        }
        return null;
    }
    out.repeatLayer = scan(ul, 0);
    // 用找到的 itemClass 抽前4项原始文本（|分隔行）
    if (out.repeatLayer) {
        var sel = '.' + out.repeatLayer.itemClass.split(' ').join('.');
        var els = ul.querySelectorAll(sel);
        out.selector = sel;
        out.samples = [];
        for (var i=0; i<Math.min(4, els.length); i++) {
            out.samples.push(els[i].innerText.replace(/\n+/g, ' | ').slice(0, 200));
        }
    }
    return JSON.stringify(out, null, 1);
})()"""
print('[item探针]', cdp.eval(js))
