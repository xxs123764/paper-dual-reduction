#!/usr/bin/env python3
"""Learn descriptive author-style statistics; compare without enforcing a persona."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import statistics
from common import (cli, count_phrase, detect_lang, fingerprint, load_text,
                    split_sentences, strip_references, write_json)

EN_CONNECTORS = ['however','therefore','thus','moreover','furthermore','additionally',
                 'meanwhile','in contrast','for example','in particular','overall','consequently']
ZH_CONNECTORS = ['因此','然而','此外','同时','首先','其次','最后','具体而言','总之','相比之下','例如']
EN_HEDGES = ['may','might','could','would','suggest','suggests','approximately','roughly','likely','possible']
ZH_HEDGES = ['可能','或许','大约','往往','倾向于','似乎','一定程度上']

def extract(text):
    body = strip_references(text)
    lang = detect_lang(body)
    sentences = split_sentences(body,lang)
    lengths = [len(re.sub(r'\s+','',s)) if lang=='zh' else len(s.split()) for s in sentences]
    paragraphs = [p for p in body.splitlines() if p.strip()]
    size = len(re.findall(r'[\u4e00-\u9fff]',body)) if lang=='zh' else len(re.findall(r'\b\w+\b',body))
    def rate(phrase):
        return round(count_phrase(body,phrase,lang)/max(size,1)*1000,2)
    def rates(phrases):
        return {p:rate(p) for p in phrases if rate(p)}
    mean = statistics.mean(lengths) if lengths else 0
    std = statistics.pstdev(lengths) if lengths else 0
    # Actual contiguous phrases, not fragments created by deleting stop words.
    phrases = Counter()
    if lang=='en':
        for sentence in sentences:
            words = re.findall(r"[A-Za-z]+(?:'[a-z]+)?",sentence.lower())
            for i in range(len(words)-2):
                phrases[' '.join(words[i:i+3])] += 1
    passive = len(re.findall(r'\b(?:is|are|was|were|been|be)\s+\w+(?:ed|en)\b',body,re.I)) if lang=='en' else body.count('被')
    punctuation = ['，','。','、','：','；','（','“'] if lang=='zh' else [',',';',':','—','(','"',"'"]
    return {'schema_version':2, 'lang':lang,
            'samples':{'sentences':len(sentences),'paragraphs':len(paragraphs),'size':size},
            'sentence':{'mean':round(mean,1),'std':round(std,1),'cv':round(std/mean,2) if mean else 0,
                        'p90':sorted(lengths)[max(0,math.ceil(len(lengths)*.9)-1)] if lengths else 0},
            'paragraph':{'mean_len':round(statistics.mean([len(p) for p in paragraphs]),1) if paragraphs else 0},
            'connectors':rates(ZH_CONNECTORS if lang=='zh' else EN_CONNECTORS),
            'hedges':rates(ZH_HEDGES if lang=='zh' else EN_HEDGES),
            'first_person':rates(['我们','本文','笔者','本研究'] if lang=='zh' else ['we','our','us']),
            'passive_rate':round(passive/max(size,1)*1000,2),
            'puncts':{p:round(body.count(p)/max(size,1)*1000,2) for p in punctuation},
            'decimal_rate':round(len(re.findall(r'\d+\.\d+',body))/max(size,1)*1000,2),
            'top_phrases':[{'phrase':p,'count':c} for p,c in phrases.most_common(20) if c>=3]}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest='cmd',required=True)
    learn = sub.add_parser('learn')
    learn.add_argument('--inputs',nargs='+',required=True)
    learn.add_argument('--out',required=True)
    learn.add_argument('--name')
    check = sub.add_parser('check')
    check.add_argument('--profile',required=True)
    check.add_argument('--input',required=True)
    check.add_argument('--json')
    args = ap.parse_args()
    if args.cmd=='learn':
        texts = [load_text(p) for p in args.inputs]
        if any(not text.strip() for text in texts):
            raise ValueError('风格样本为空，不生成画像')
        languages = {detect_lang(strip_references(t)) for t in texts}
        if len(languages)>1:
            raise ValueError('请按语言分别学习画像')
        result = extract('\n'.join(texts))
        result['source_count']=len(texts)
        result['source_sha256']=[fingerprint(t) for t in texts]
        result['label']=args.name or 'author'
        result['low_confidence']=len(texts)<2 or result['samples']['size']<3000
        write_json(args.out,result)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 0
    profile = json.loads(Path(args.profile).read_text(encoding='utf-8-sig'))
    if profile.get('schema_version')!=2:
        raise ValueError('旧画像统计口径不同，请使用 learn 重新生成 v2 画像')
    text = load_text(args.input)
    if not text.strip():
        raise ValueError('风格检查输入为空')
    current = extract(text)
    if profile['lang'] != current['lang']:
        raise ValueError('画像与待检查稿件语言不同')
    warns = []
    for label, a, b, tolerance in (
        ('句长均值',current['sentence']['mean'],profile['sentence']['mean'],.30),
        ('句长离散度',current['sentence']['cv'],profile['sentence']['cv'],.40),
        ('段落均长',current['paragraph']['mean_len'],profile['paragraph']['mean_len'],.40)):
        if b and abs(a-b)/b>tolerance:
            warns.append('%s 差异较大，结合体裁复核' % label)
    if profile.get('low_confidence') or current['samples']['size']<500:
        warns.append('样本量较小，只作描述性参考')
    r = {'schema_version':2, 'input_sha256':fingerprint(text),
         'profile_sha256':fingerprint(Path(args.profile).read_text(encoding='utf-8-sig')),
         'verdict':'WARN' if warns else 'PASS','warns':warns,'current':current,
         'note':'不强制模仿统计分布，不据此认定作者身份或 AI 生成。'}
    if args.json:
        write_json(args.json,r)
    print(json.dumps(r,ensure_ascii=False,indent=2))
    return 1 if warns else 0

if __name__=='__main__':
    cli(main)
