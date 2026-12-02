# -*- coding: utf-8 -*-
"""probe_chat_html_0920.py — .user-list 原始HTML结构（截断2000字符）"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_auto_apply_v17 import CDP

cdp = CDP()
js = r"""(function(){
    var ul = document.querySelector('.user-list');
    if (!ul) return 'NO .user-list';
    var html = ul.innerHTML.replace(/\s+/g, ' ');
    return html.slice(0, 2000);
})()"""
print('[HTML]', cdp.eval(js))
