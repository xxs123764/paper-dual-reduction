#!/usr/bin/env python3
"""Readable, ordered paragraph comparison with lexical overlap statistics."""
import argparse
import difflib
import html
from itertools import zip_longest
from pathlib import Path
import re
from common import cli, detect_lang, gram_set, load_text, write_text

def paras(text):
    return [p for p in text.splitlines() if p.strip()]

def align(original, revised):
    result = []
    matcher = difflib.SequenceMatcher(None,original,revised,autojunk=False)
    for tag,i,j,k,l in matcher.get_opcodes():
        for a,b in zip_longest(original[i:j],revised[k:l],fillvalue=''):
            kind = '未改' if tag=='equal' else ('新增' if not a else ('删除' if not b else '改写'))
            result.append((a,b,kind))
    return result

def diff_html(a,b):
    if not a:
        return '<td></td><td class="new">%s</td>' % html.escape(b)
    if not b:
        return '<td class="del">%s</td><td></td>' % html.escape(a)
    # Whitespace is a token; Chinese characters are individually highlightable.
    def tokens(text):
        return re.findall(r'[\u4e00-\u9fff]|[A-Za-z0-9_]+|\s+|.',text)
    wa,wb=tokens(a),tokens(b)
    left,right=[],[]
    for tag,i,j,k,l in difflib.SequenceMatcher(None,wa,wb,autojunk=False).get_opcodes():
        x,y=html.escape(''.join(wa[i:j])),html.escape(''.join(wb[k:l]))
        left.append(x if tag=='equal' else '<mark>'+x+'</mark>')
        right.append(y if tag=='equal' else '<mark>'+y+'</mark>')
    return '<td>%s</td><td>%s</td>' % (''.join(left),''.join(right))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--original',required=True)
    ap.add_argument('--revised',required=True)
    ap.add_argument('--out',required=True)
    ap.add_argument('--pairs',help='可选 TSV：原文片段 TAB 改稿片段 TAB 策略')
    args=ap.parse_args()
    original,revised=load_text(args.original),load_text(args.revised)
    strategies=[]
    if args.pairs:
        for line in Path(args.pairs).read_text(encoding='utf-8-sig').splitlines():
            parts=line.split('\t')
            if len(parts)!=3:
                raise ValueError('策略 TSV 每行必须有三列')
            strategies.append(parts)
    language=detect_lang(original)
    go,gr=gram_set(original,8,language),gram_set(revised,8,language)
    retained='不适用（原文不足 8 个单位）' if not go else '%.1f%%' % (len(go & gr)/len(go)*100)
    rows=[]
    for i,(a,b,kind) in enumerate(align(paras(original),paras(revised)),1):
        strategy='；'.join(s for x,y,s in strategies if x and y and x in a and y in b)
        rows.append('<tr><td>%d · %s<br>%s</td>%s</tr>' %
                    (i,kind,html.escape(strategy),diff_html(a,b)))
    doc=('<!DOCTYPE html><html lang="zh-CN"><meta charset="UTF-8"><title>论文改写对照</title>'
         '<style>body{font-family:system-ui;max-width:1200px;margin:32px auto;padding:16px;line-height:1.6}'
         'table{border-collapse:collapse;width:100%}td,th{border:1px solid #bbb;padding:12px;vertical-align:top}'
         'td{white-space:pre-wrap;overflow-wrap:anywhere}td:nth-child(2),td:nth-child(3){width:44%}'
         'mark{background:#ffe7a0}.new{background:#e8f5e9}.del{background:#fdecea}</style>'
         '<h1>论文改写对照</h1><p>8-gram 保留率：'+retained+
         '。中文按字符、英文按词；与 reduction_check.py 口径相同，不等于官方相似率。</p>'
         '<p>按段落顺序展示。拆分、合并与移动后的配对需人工核对；此表不验证语义。</p>'
         '<table><thead><tr><th>条目 / 策略</th><th>原文</th><th>改稿</th></tr></thead><tbody>'+
         ''.join(rows)+'</tbody></table></html>')
    write_text(args.out,doc)
    print('对照报告 → '+args.out)

if __name__=='__main__':
    cli(main)
