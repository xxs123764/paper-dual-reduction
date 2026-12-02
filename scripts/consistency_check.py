#!/usr/bin/env python3
"""Compare cross-reference tokens, new acronyms and protected term spellings."""
import argparse
from collections import Counter
import json
import re
from common import cli, load_text, provenance, write_json

XREF = re.compile(r'\b(Figure|Fig\.|Table|Equation|Eq\.|Section)\s*\(?'
                  r'(\d+(?:\.\d+)*[a-z]?)\)?|'
                  r'(图|表|式|节)\s*[（(]?(\d+(?:\.\d+)*[a-z]?)[）)]?', re.I)
ALIASES = {'figure':'figure', 'fig.':'figure', 'table':'table', 'equation':'equation',
           'eq.':'equation', 'section':'section', '图':'figure', '表':'table', '式':'equation', '节':'section'}

def xrefs(text):
    out = Counter()
    for m in XREF.finditer(text):
        kind, number = (m[1], m[2]) if m[1] else (m[3], m[4])
        out[ALIASES[kind.lower()] + ':' + number.lower()] += 1
    return out

def acronyms(text):
    return set(re.findall(r'\b[A-Z][A-Z0-9]{1,11}\b', text))

def load_whitelist(path):
    if not path:
        return []
    return re.findall(r'^\s*-\s*\[[xX]\]\s*`([^`]+)`', load_text(path), flags=re.M)

def term_matches(text, term, variants=False):
    if variants:
        core = re.sub(r'[\s\-]', '', term)
        pat = r'[\s\-]*'.join(map(re.escape, core))
    else:
        pat = re.escape(term)
    if re.match(r'[A-Za-z0-9]', term):
        pat = r'(?<![A-Za-z0-9])' + pat
    if re.search(r'[A-Za-z0-9]$', term):
        pat += r'(?![A-Za-z0-9])'
    return re.findall(pat, text, re.I if variants else 0)

def compare(original, revised, terms=()):
    warns, infos = [], []
    xo, xr = xrefs(original), xrefs(revised)
    if xo-xr:
        warns.append('交叉引用减少：' + json.dumps(dict(xo-xr), ensure_ascii=False))
    if xr-xo:
        warns.append('交叉引用增加：' + json.dumps(dict(xr-xo), ensure_ascii=False))
    for acro in sorted(acronyms(revised)-acronyms(original)):
        if not re.search(r'[（(]\s*' + re.escape(acro) + r'\s*[)）]', revised):
            warns.append('新缩写未见括号定义（启发式）：' + acro)
    for term in terms:
        before, after = term_matches(original, term), term_matches(revised, term)
        if before and not after:
            warns.append('保护术语丢失：' + term)
        bad = sorted(set(v for v in term_matches(revised, term, True) if v != term))
        if bad:
            warns.append('保护术语写法变体：' + term + ' → ' + ', '.join(bad))
    return {'schema_version': 2, **provenance(original, revised), 'warns':warns, 'infos':infos,
            'verdict':'FAIL' if warns else 'PASS', 'protected_terms':list(terms),
            'xref_orig':dict(xo), 'xref_rev':dict(xr),
            'limitations':['只对比引用标记及次数，不验证被引用图表、公式对象是否存在。',
                           '括号定义和术语变体规则是启发式，需人工确认。']}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--original', required=True)
    ap.add_argument('--revised', required=True)
    ap.add_argument('--whitelist')
    ap.add_argument('--json')
    args = ap.parse_args()
    r = compare(load_text(args.original), load_text(args.revised), load_whitelist(args.whitelist))
    if args.json:
        write_json(args.json, r)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 1 if r['warns'] else 0

if __name__ == '__main__':
    cli(main)
