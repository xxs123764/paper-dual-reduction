#!/usr/bin/env python3
"""Extract candidate protected terms; selected terms are spelling constraints."""
import argparse
from collections import Counter
import re
from common import cli, load_text, strip_references, write_text

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--input',required=True)
    ap.add_argument('--out',required=True)
    ap.add_argument('--min-count',type=int,default=1)
    args=ap.parse_args()
    if args.min_count<1:
        ap.error('--min-count 必须为正整数')
    text=strip_references(load_text(args.input))
    if not text.strip():
        raise ValueError('输入为空')
    groups={
        '缩写候选':Counter(re.findall(r'\b[A-Z][A-Z0-9]{1,11}\b',text)),
        '专名短语候选':Counter(re.findall(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}\b',text)),
        '数值与单位候选':Counter(re.findall(r'\d+(?:\.\d+)?\s*(?:kHz|Hz|dB|mm|samples?|rpm|Nm|hp)\b',text)),
        '数学符号候选':Counter(re.findall(r'[αβγδϵθλμτσφψΩΔ](?:_[A-Za-z0-9]+)?',text))}
    lines=['# 保护术语候选','','这些词项只是候选；执行者按原文核验后选用。无需因机械确认而阻塞已获授权的改写。',
           '自动抽取对中文专名覆盖有限，请补入需要保护的中文术语。',
           '勾选项由一致性脚本检查拼写和是否整项丢失；不强制术语出现次数完全相同。','']
    stop={'THE','AND','FOR','WITH','THIS','THAT','OUR'}
    for title,terms in groups.items():
        lines += ['## '+title]
        for term,count in terms.most_common(50):
            if count>=args.min_count and term not in stop:
                lines.append('- [x] `%s` （%d 次）' % (term,count))
        lines += ['']
    lines += ['取消保护可改为 `- [ ]`，新增术语按 `- [x] ` 后跟反引号包裹术语的格式填写。']
    write_text(args.out,'\n'.join(lines)+'\n')
    print('候选白名单 → '+args.out)

if __name__=='__main__':
    cli(main)
