#!/usr/bin/env python3
"""Summarize actual checks without treating missing checks as success."""
import argparse
import html
import json
from pathlib import Path
from common import cli, fingerprint, load_text, provenance, write_json, write_text
from reduction_check import compare

def evidence(path, expected):
    data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict):
        raise ValueError('检查记录必须是 JSON 对象')
    for key,value in expected.items():
        if data.get(key) != value:
            raise ValueError('检查记录与当前稿件不匹配：' + str(path))
    return data

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--original', required=True)
    ap.add_argument('--revised', required=True)
    ap.add_argument('--mode', choices=['ai','dup'], default='dup')
    ap.add_argument('--out', required=True)
    ap.add_argument('--json')
    ap.add_argument('--consistency')
    ap.add_argument('--review', help='人工逐句复核 JSON；格式见 references/validation.md')
    ap.add_argument('--style-check', help='learn_style.py check --json 的结果')
    ap.add_argument('--style-result', help='旧版文字断言，仅展示为未验证，不构成通过证据')
    ap.add_argument('--require-style', action='store_true')
    ap.add_argument('--queries-before', type=int)
    ap.add_argument('--queries-after', type=int)
    ap.add_argument('--min-query-drop', type=float, help='可选的用户约定命中减少比例，0~1')
    ap.add_argument('--plan-total', type=int)
    ap.add_argument('--plan-done', type=int)
    args = ap.parse_args()
    if (args.queries_before is None) != (args.queries_after is None):
        ap.error('查询前后计数必须同时提供')
    if (args.plan_total is None) != (args.plan_done is None):
        ap.error('计划总数与完成数必须同时提供')
    for name in ('queries_before','queries_after','plan_total','plan_done'):
        if getattr(args,name) is not None and getattr(args,name) < 0:
            ap.error('计数不能为负数')
    if args.plan_total is not None and args.plan_done > args.plan_total:
        ap.error('完成数不能大于计划数')
    if args.min_query_drop is not None and not 0 <= args.min_query_drop <= 1:
        ap.error('--min-query-drop 必须在 0~1 之间')
    orig, rev = load_text(args.original), load_text(args.revised)
    hashes = provenance(orig,rev)
    fid = compare(orig, rev, args.mode)
    checks = {'fidelity':{'status':fid['verdict'], 'result':fid},
              'consistency':{'status':'NOT_RUN'},
              'semantic_review':{'status':'NOT_RUN'},
              'style':{'status':'NOT_RUN', 'required':args.require_style},
              'queries':{'status':'NOT_RUN'}, 'plan':{'status':'NOT_RUN'}}
    if args.consistency:
        c = evidence(args.consistency, hashes)
        if c.get('schema_version') != 2 or c.get('verdict') not in ('PASS','FAIL') or not isinstance(c.get('warns'),list):
            raise ValueError('无效的一致性记录，请重跑 consistency_check.py')
        checks['consistency'] = {'status':'FAIL' if c['warns'] else c['verdict'], 'result':c}
    if args.review:
        review = evidence(args.review, hashes)
        required = ('numbers_and_objects','units_and_precision','citations_and_sources',
                    'equations_and_symbols','negation_and_scope','claims_and_limitations')
        if any(review.get(key) not in ('PASS','FAIL','NOT_APPLICABLE') for key in required):
            raise ValueError('人工复核记录缺少检查项，格式见 references/validation.md')
        if not isinstance(review.get('notes'),str) or not review['notes'].strip():
            raise ValueError('人工复核需要 notes，记录实际核验范围及残留问题')
        state = 'FAIL' if any(review[key]=='FAIL' for key in required) else 'PASS'
        checks['semantic_review']={'status':state,'result':review,'note':'执行者提交的人工复核声明，非机器证明'}
    if args.style_check:
        style = evidence(args.style_check, {'input_sha256':fingerprint(rev)})
        if style.get('schema_version') != 2 or style.get('verdict') not in ('PASS','WARN','FAIL'):
            raise ValueError('无效的风格检查记录')
        checks['style']={'status':style['verdict'],'result':style,'required':args.require_style}
    elif args.style_result:
        checks['style']['note']='未核验的旧版文字断言：'+args.style_result
    if args.queries_before is not None:
        before, after = args.queries_before,args.queries_after
        drop = (before-after)/before if before else None
        status = 'RECORDED'
        if args.min_query_drop is not None:
            status = ('PASS' if drop >= args.min_query_drop else 'FAIL') if drop is not None else 'INCOMPLETE'
        checks['queries']={'status':status,'before':before,'after':after,'drop':drop,
                           'note':'人工提供的计数；查询对象须配对且记录来源，不代表官方相似率。'}
    elif args.min_query_drop is not None:
        checks['queries']['status']='INCOMPLETE'
    if args.plan_total is not None:
        checks['plan']={'status':'PASS' if args.plan_done==args.plan_total else 'INCOMPLETE',
                        'total':args.plan_total,'done':args.plan_done}
    required = [checks[k]['status'] for k in ('fidelity','consistency','semantic_review')]
    if args.require_style or args.style_check:
        required.append(checks['style']['status'])
    if args.min_query_drop is not None:
        required.append(checks['queries']['status'])
    if args.plan_total is not None:
        required.append(checks['plan']['status'])
    status = 'FAIL' if 'FAIL' in required else ('PASS' if all(x=='PASS' for x in required) else 'INCOMPLETE')
    label = {'PASS':'已完成约定检查（含人工复核记录）', 'FAIL':'发现问题，需复核处理',
             'INCOMPLETE':'检查尚未完成，可交付带状态说明的草稿'}[status]
    r = {'schema_version':2, **hashes,'status':status,'checks':checks,
         'note':'未执行项不计为通过。报告不证明官方查重/AIGC通过，也不证明语义绝对一致。'}
    sections = ''.join('<h2>%s · %s</h2><pre>%s</pre>' %
                       (html.escape(key),html.escape(value['status']),
                        html.escape(json.dumps(value,ensure_ascii=False,indent=2))) for key,value in checks.items())
    doc = ('<!DOCTYPE html><html lang="zh-CN"><meta charset="UTF-8"><title>论文改写检查报告</title>'
           '<style>body{max-width:960px;margin:32px auto;padding:16px;font-family:system-ui;line-height:1.6}'
           'pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f4f6;padding:16px}</style>'
           '<h1>论文改写检查报告</h1><p><b>%s</b> · %s</p><p>%s</p>%s</html>' %
           (html.escape(label),status,html.escape(r['note']),sections))
    write_text(args.out,doc)
    if args.json:
        write_json(args.json,r)
    print(status+' → '+args.out)
    return {'PASS':0,'FAIL':1,'INCOMPLETE':3}[status]

if __name__ == '__main__':
    cli(main)
