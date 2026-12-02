#!/usr/bin/env python3
"""Build a reviewable plan from local candidates or externally recorded matches."""
import argparse
import json
from pathlib import Path
from common import cli, fingerprint, load_text, split_sentences, strip_references, write_text
from build_queries import RISK_KW

def cell(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--original', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--hits', help='TSV：原文完整句或连续片段 TAB 来源；不代表已核验')
    ap.add_argument('--scan', help='ai_scan.py 的 JSON')
    ap.add_argument('--batch-size', type=int, default=10)
    args = ap.parse_args()
    if args.batch_size < 1:
        ap.error('--batch-size 必须为正整数')
    text = load_text(args.original)
    if not text.strip():
        raise ValueError('原文为空')
    sentences = split_sentences(strip_references(text))
    candidates = {}
    if args.scan:
        scan = json.loads(Path(args.scan).read_text(encoding='utf-8-sig'))
        if scan.get('input_sha256') != fingerprint(text):
            raise ValueError('扫描结果与当前原文不匹配，请重跑 ai_scan.py')
        candidates = {x['sentence']:x.get('reasons', []) for x in scan.get('candidate_sentences', [])}
    hits = []
    if args.hits:
        for line in Path(args.hits).read_text(encoding='utf-8-sig').splitlines():
            if not line.strip():
                continue
            parts = line.split('\t',1)
            if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
                raise ValueError('命中 TSV 每行必须为非空原文片段 TAB 来源')
            if parts[0].strip() not in text:
                raise ValueError('命中片段不在当前原文中：' + parts[0][:50])
            if not any(parts[0].strip() in sentence for sentence in sentences):
                raise ValueError('命中片段跨句或不在正文单句中，请拆为每句一行：' + parts[0][:50])
            hits.append((parts[0].strip(),parts[1].strip()))
    rows = []
    for s in sentences:
        categories = [cat for cat, words in RISK_KW.items() if any(w in s.lower() for w in words)]
        sources = [source for fragment,source in hits if fragment in s]
        reasons = list(candidates.get(s, []))
        if categories or sources or reasons:
            why = '；'.join(categories + reasons + (['外部命中待核验：'+'；'.join(sources)] if sources else []))
            strategy = '保留出处，按观点重新组织' if sources else '删冗余或调整句法；不增加事实'
            rows.append((s, why, strategy))
    lines = ['# 改写候选计划', '', '候选不等于必须修改。无问题的句子允许保留。',
             '原文 SHA256：`'+fingerprint(text)+'`', '',
             '| 批次 | # | 原句 | 提示依据 | 建议 |', '|---|---|---|---|---|']
    for i, (s, why, strategy) in enumerate(rows):
        lines.append('| %d | %d | %s | %s | %s |' %
                     (i//args.batch_size+1,i+1,cell(s),cell(why),cell(strategy)))
    lines += ['', '共 %d 条候选；已获直接改写授权时可按此计划继续，无需重复审批。' % len(rows)]
    write_text(args.out, '\n'.join(lines)+'\n')
    print('计划候选：%d → %s' % (len(rows),args.out))

if __name__ == '__main__':
    cli(main)
