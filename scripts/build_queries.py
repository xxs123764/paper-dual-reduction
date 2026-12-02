#!/usr/bin/env python3
"""Generate local search candidates; never uploads text or performs searches."""
import argparse
from common import cli, fingerprint, load_text, split_sentences, strip_references, write_json, write_text

RISK_KW = {
    '综述表述':['has been widely','have been widely','in recent years','previous studies',
                'many studies','commonly used','受到广泛关注','广泛应用','近年来','研究表明'],
    '数据集描述':['dataset','benchmark','sampling frequency','sampling rate','accelerometer',
                  '采样频率','试验台','数据集','试验数据'],
    '方法定义':['is defined as','is computed as','denoted by','is given by','定义为','计算公式','表达式为']}

def extract(text, max_q):
    items = []
    for i, sentence in enumerate(split_sentences(strip_references(text)),1):
        categories = [cat for cat,kws in RISK_KW.items() if any(k in sentence.lower() for k in kws)]
        if categories:
            # Keep full sentence and stable ID for paired before/after review.
            words = sentence.split()
            fragment = ' '.join(words[:12]) if len(words)>12 else sentence[:40]
            fragment = fragment.strip(' ,.;、，。；"「」')
            items.append({'id':'S%04d'%i,'sentence':sentence,'categories':categories,
                          'query':'"'+fragment.replace('"','')+'"'})
        if len(items)>=max_q:
            break
    return items

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--input',required=True)
    ap.add_argument('--out',required=True)
    ap.add_argument('--max',type=int,default=20)
    ap.add_argument('--json')
    args = ap.parse_args()
    if args.max<1:
        ap.error('--max 必须为正整数')
    text=load_text(args.input)
    if not text.strip():
        raise ValueError('输入为空')
    items=extract(text,args.max)
    lines=['# 外部比对候选清单','','仅生成查询，不自动联网。关键词命中不是抄袭证据；搜索零命中不代表无重复。',
           '对未公开稿件，联网前先确认作者允许提交给搜索服务。',
           '改前改后必须按同一原文片段配对记录；不可比较两组独立抽样的命中数。','']
    for item in items:
        lines += ['## '+item['id']+' · '+' / '.join(item['categories']),item['sentence'],
                  '查询：`'+item['query'].replace('`','')+'`','来源、核验日期及实际重合片段：待记录','']
    write_text(args.out,'\n'.join(lines))
    if args.json:
        write_json(args.json,{'schema_version':2,'input_sha256':fingerprint(text),'candidates':items})
    print('生成 %d 条候选 → %s' % (len(items),args.out))

if __name__=='__main__':
    cli(main)
