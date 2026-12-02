"""Shared local text I/O and conservative lexical checks (Python 3.9+)."""
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata
import zipfile
from xml.etree import ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'

def configure_stdio():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')

def load_text(path):
    """Extract review text, including DOCX tables; never write back a document."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == '.docx':
        with zipfile.ZipFile(path) as z:
            root = ET.fromstring(z.read('word/document.xml'))
        lines = []
        for p in root.iter(W + 'p'):
            chunks = []
            for node in p.iter():
                if node.tag == W + 't':
                    chunks.append(node.text or '')
                elif node.tag in (W + 'br', W + 'cr'):
                    chunks.append('\n')
                elif node.tag == W + 'tab':
                    chunks.append('\t')
            if chunks:
                lines.append(''.join(chunks))
        return '\n'.join(lines)
    if suffix == '.pdf':
        try:
            import pymupdf
        except ImportError as exc:
            raise ValueError('读取 PDF 需可选依赖 PyMuPDF；也可先提供 UTF-8 TXT/DOCX。') from exc
        with pymupdf.open(path) as doc:
            return '\n'.join(page.get_text() for page in doc)
    if suffix not in ('.txt', '.md', '.tex'):
        raise ValueError('不支持的输入格式：' + suffix)
    return path.read_text(encoding='utf-8-sig', errors='strict')

def write_text(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding='utf-8')

def write_json(path, value):
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2) + '\n')

def fingerprint(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def provenance(original, revised):
    return {'original_sha256': fingerprint(original), 'revised_sha256': fingerprint(revised)}

def detect_lang(text):
    zh = len(re.findall(r'[\u4e00-\u9fff]', text))
    en = len(re.findall(r'[A-Za-z]', text))
    return 'zh' if zh > en else 'en'

def split_sentences(text, lang=None):
    masked = re.sub(r'\b(?:e\.g\.|i\.e\.|et al\.|Fig\.|Eq\.|Dr\.|Prof\.)',
                    lambda m: m.group().replace('.', '\ue000'), text, flags=re.I)
    parts = re.split(r'(?<=[。！？!?])\s*|(?<=\.)\s+|\n+', masked)
    return [p.replace('\ue000', '.').strip() for p in parts if p.strip()]

def tokenize(text, zh=False):
    text = unicodedata.normalize('NFKC', text).lower()
    if zh:
        return re.findall(r'[\w]', text, flags=re.UNICODE)
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", text)

def ngrams(tokens, n):
    return {tuple(tokens[i:i+n]) for i in range(len(tokens)-n+1)}

def gram_set(text, n=8, lang=None):
    lang = lang or detect_lang(text)
    result = set()
    for s in split_sentences(text, lang):
        result.update(ngrams(tokenize(s, lang == 'zh'), n))
    return result

def strip_references(text):
    return re.split(r'(?im)^\s*(?:references|bibliography|参考文献)\s*[:：]?\s*$', text)[0]

def count_phrase(text, phrase, lang='en'):
    if lang == 'zh':
        return text.count(phrase)
    return len(re.findall(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', text, flags=re.I))

def cli(main):
    configure_stdio()
    try:
        code = main()
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
        print('错误：' + str(exc), file=sys.stderr)
        code = 2
    sys.exit(code or 0)
