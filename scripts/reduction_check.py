#!/usr/bin/env python3
"""Conservative lexical fidelity and change statistics; not semantic validation."""
import argparse
from collections import Counter
import json
import re
import unicodedata
from common import (cli, detect_lang, gram_set, load_text, ngrams, provenance,
                    split_sentences, tokenize, write_json)

NUM_RE = re.compile(r'(?<![A-Za-z0-9_.])(?:[+\-−][ \t]*)?(?:\d+(?:[.,]\d+)*|\.\d+)'
                    r'(?:[eE][+\-−]?\d+|\s*[×x]\s*10\s*\^\s*[+\-−]?\d+)?'
                    r'\s*[%‰]?(?![0-9])')
UNIT_RE = re.compile(r'(?<![A-Za-z0-9_])((?:[+\-−][ \t]*)?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+\-]?\d+)?)'
                     r'\s*(kHz|MHz|GHz|Hz|mV|kV|V|mA|A|ms|μs|µs|us|ns|s|min|h|'
                     r'mm|cm|km|m|kg|mg|g|mL|ml|L|dB|MPa|kPa|Pa|rpm|K|°C|℃|'
                     r'samples?|datasets?|毫米|厘米|千米|米|千克|毫克|克|秒|分钟|小时|赫兹)'
                     r'(?![A-Za-z])')
CIT_RE = re.compile(r'\[\d+(?:\s*[-–,，]\s*\d+)*\]|'
                    r'\\cite\w*\*?(?:\[[^\]]*\]){0,2}\{[^}]+\}|'
                    r'[（(][A-Z][^()（）\n]{0,120}?[,，]\s*\d{4}[a-z]?[)）]')

def normalize(text):
    return unicodedata.normalize('NFKC', text).replace('−', '-')

def extract_numbers(text):
    return Counter(re.sub(r'\s+', '', m.group()) for m in NUM_RE.finditer(normalize(text)))

def extract_citations(text):
    return Counter(re.sub(r'\s+', '', m.group()) for m in CIT_RE.finditer(text))

def extract_quantities(text):
    return Counter(re.sub(r'\s+', '', number) + ' ' + unit for number, unit in UNIT_RE.findall(normalize(text)))

def compare(original, revised, mode='dup', lang=None):
    lang = lang or detect_lang(original)
    on, rn = extract_numbers(original), extract_numbers(revised)
    oc, rc = extract_citations(original), extract_citations(revised)
    oq, rq = extract_quantities(original), extract_quantities(revised)
    og, rg = gram_set(original, 8, lang), gram_set(revised, 8, lang)
    rev_six = gram_set(revised, 6, lang)
    sentences = split_sentences(original, lang)
    changed, short = 0, 0
    for s in sentences:
        grams = ngrams(tokenize(s, lang == 'zh'), 6)
        if not grams:
            short += 1
        elif len(grams & rev_six) / len(grams) < 0.4:
            changed += 1
    evaluated = len(sentences) - short
    missing, added = dict(on-rn), dict(rn-on)
    cm, ca = dict(oc-rc), dict(rc-oc)
    qm, qa = dict(oq-rq), dict(rq-oq)
    reasons = []
    if not original.strip() or not revised.strip():
        reasons.append('原文或改稿为空')
    for value, label in ((missing, '数字缺失或变化'), (added, '新增或变化的数字'),
                         (cm, '引用缺失'), (ca, '引用新增'),
                         (qm, '数值与单位组合缺失'), (qa, '数值与单位组合新增')):
        if value:
            reasons.append(label)
    return {
        'schema_version': 2, 'mode': mode, 'lang': lang, **provenance(original, revised),
        'numbers_missing': missing, 'numbers_added': added,
        'numbers_missing_count': sum(missing.values()),
        'citations_missing': cm, 'citations_added': ca,
        'citations_missing_count': sum(cm.values()),
        'citation_count_original': sum(oc.values()), 'citation_count_revised': sum(rc.values()),
        'quantities_missing': qm, 'quantities_added': qa,
        'retained_8gram_ratio': round(len(og & rg)/len(og), 4) if og else None,
        'changed_ratio': round(changed/evaluated, 4) if evaluated else None,
        'changed_sentence_count': changed, 'evaluated_sentence_count': evaluated,
        'short_sentences_not_evaluated': short, 'total_sentence_count_original': len(sentences),
        'char_len_original': len(original), 'char_len_revised': len(revised),
        'verdict': 'FAIL' if reasons else 'PASS', 'reasons': reasons,
        'limitations': ['PASS 仅表示已实现的文本规则未发现差异，不证明语义保真。',
                       '改写比例与 8-gram 保留率仅为描述统计，不设强制改写额度。',
                       '数字与对象对应关系、公式、否定、限定范围及引用归属需逐句人工复核。',
                       '识别不覆盖全部单位、引文格式、文字数字或嵌入式对象。']}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--original', required=True)
    ap.add_argument('--revised', required=True)
    ap.add_argument('--mode', choices=['ai', 'dup'], default='dup')
    ap.add_argument('--lang', choices=['zh', 'en'])
    ap.add_argument('--json')
    args = ap.parse_args()
    r = compare(load_text(args.original), load_text(args.revised), args.mode, args.lang)
    if args.json:
        write_json(args.json, r)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 1 if r['verdict'] == 'FAIL' else 0

if __name__ == '__main__':
    cli(main)
