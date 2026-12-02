#!/usr/bin/env python3
"""Local writing-style observations. Does not detect AI authorship or AI percentage."""
import argparse
from collections import Counter
import json
import re
import statistics
from common import (cli, count_phrase, detect_lang, fingerprint, load_text,
                    split_sentences, strip_references, write_json)

ZH_PHRASES = ['综上所述', '值得注意的是', '毋庸置疑', '显而易见', '广泛应用',
              '受到广泛关注', '进行分析', '进行研究', '此外', '因此', '然而']
EN_PHRASES = ['it is worth noting', 'in conclusion', 'furthermore', 'moreover',
              'comprehensive framework', 'plays a crucial role', 'delve', 'leverage']

def cv(values):
    return round(statistics.pstdev(values)/statistics.mean(values), 3) if values and statistics.mean(values) else 0.0

def analyze(text):
    body = strip_references(text)
    lang = detect_lang(body)
    paragraphs = [p.strip() for p in body.splitlines() if p.strip()]
    words = len(re.findall(r'[\u4e00-\u9fff]', body)) if lang == 'zh' else len(re.findall(r'\b\w+\b', body))
    phrases = ZH_PHRASES if lang == 'zh' else EN_PHRASES
    counts = {w:count_phrase(body, w, lang) for w in phrases if count_phrase(body, w, lang)}
    candidates, flags, lengths, starts = [], [], [], Counter()
    sid = 0
    for pi, paragraph in enumerate(paragraphs, 1):
        for sentence in split_sentences(paragraph, lang):
            sid += 1
            length = len(re.sub(r'\s+', '', sentence)) if lang == 'zh' else len(sentence.split())
            lengths.append(length)
            start = sentence[:4] if lang == 'zh' else ' '.join(sentence.lower().split()[:3])
            starts[start] += 1
            reasons = []
            if length > (70 if lang == 'zh' else 40):
                reasons.append('句子较长，可检查是否需要拆分')
            hits = [w for w in phrases if count_phrase(sentence,w,lang) and counts[w] >= 3]
            if hits:
                reasons.append('重复表达：' + ', '.join(hits))
            if reasons:
                candidates.append({'id':'S%04d' % sid, 'paragraph':pi, 'sentence':sentence,
                                   'reasons':reasons, 'kind':'style_candidate'})
    if len(lengths) >= 8 and cv(lengths) < .35:
        flags.append('句长分布较均匀；是否影响阅读需结合体裁判断')
    if any(c >= 3 for c in starts.values()):
        flags.append('多个句子开头相同，可检查是否有必要保留')
    return {'schema_version':2, 'input_sha256':fingerprint(text),
            'meta':{'lang':lang, 'paragraph_count':len(paragraphs), 'sentence_count':sid,
                    'sample_size':words, 'small_sample':words < (1000 if lang == 'zh' else 500),
                    'note':'仅为文风观察，不判断作者身份，不输出 AI 率。'},
            'sentence_layer':{'lengths':lengths,'cv':cv(lengths)},
            'lexicon_layer':{'phrase_counts':counts}, 'candidate_flags':flags,
            'candidate_sentences':candidates}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--input', help='TXT/MD/TEX/DOCX/PDF')
    group.add_argument('--docx', help='兼容旧参数')
    ap.add_argument('--json')
    ap.add_argument('--quiet', action='store_true')
    args = ap.parse_args()
    text = load_text(args.input or args.docx)
    if not text.strip():
        raise ValueError('输入文本为空')
    result = analyze(text)
    if args.json:
        write_json(args.json, result)
    if not args.quiet:
        print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__ == '__main__':
    cli(main)
