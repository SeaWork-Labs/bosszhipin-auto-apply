# -*- coding: utf-8 -*-
"""probe_chat_dom_0920.py — 聊天页真实DOM探针（reply_stats.py 选择器全空，需实测结构）"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_auto_apply_v17 import CDP

CHAT_URL = 'https://www.zhipin.com/web/geek/chat'

cdp = CDP()
cdp.nav(CHAT_URL)
time.sleep(6)

# 1) 列表容器结构：找 li / item 类名密度最高的层
js = r"""(function(){
    var out = {url: location.href};
    // 候选容器：文本多、子项重复结构的 ul/div
    var cands = ['.user-list-wrap', '.chat-list', '.friend-list', '.main-list',
                 '.chat-user-list', '.user-list', '.im-list', '#chat-list',
                 '.chat-conversation', '.conversation-list'];
    out.containers = {};
    cands.forEach(function(c){
        var el = document.querySelector(c);
        if (el) out.containers[c] = {children: el.children.length,
                                     text: (el.innerText||'').slice(0,120)};
    });
    // 全页 li 数量 + 第一个 li 的 class 链
    var lis = document.querySelectorAll('li');
    out.li_count = lis.length;
    if (lis.length) {
        var li0 = lis[0];
        out.li0_class = li0.className;
        out.li0_text = (li0.innerText||'').replace(/\n+/g,' | ').slice(0,150);
        // li0 的父链 class
        var chain = [];
        var p = li0.parentElement;
        while (p && p.tagName !== 'BODY' && chain.length < 5) {
            chain.push(p.tagName + '.' + (p.className||'').toString().split(' ')[0]);
            p = p.parentElement;
        }
        out.li0_parent_chain = chain;
    }
    // 2) 内嵌 iframe？（Boss聊天可能在 iframe 里）
    out.iframes = [];
    document.querySelectorAll('iframe').forEach(function(f){
        out.iframes.push(f.src || f.id || f.className || 'anon');
    });
    return JSON.stringify(out, null, 1);
})()"""
print('[DOM探针]', cdp.eval(js))
