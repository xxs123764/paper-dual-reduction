"""Public CLI integration checks and input/evidence boundary cases."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import test_regressions as helpers

ROOT=helpers.ROOT

class Workflow(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d=Path(self.tmp.name)

    put=helpers.Regressions.put
    run_cli=helpers.Regressions.run_cli

    def prepare_evidence(self, original='We tested the model on 3 datasets.', revised='We evaluated the model on 3 datasets.'):
        self.original=self.put('original.txt',original)
        self.revised=self.put('revised.txt',revised)
        self.consistency=self.d/'consistency.json'
        p=self.run_cli('consistency_check','--original',self.original,'--revised',self.revised,'--json',self.consistency)
        self.assertEqual(p.returncode,0,p.stderr)
        self.review=self.d/'review.json'
        data={'original_sha256':hashlib.sha256(original.encode()).hexdigest(),
              'revised_sha256':hashlib.sha256(revised.encode()).hexdigest(),
              'numbers_and_objects':'PASS','units_and_precision':'PASS','citations_and_sources':'NOT_APPLICABLE',
              'equations_and_symbols':'NOT_APPLICABLE','negation_and_scope':'PASS','claims_and_limitations':'PASS',
              'notes':'Test fixture: inspected the unchanged 3-dataset count; no equations or citations present.'}
        self.review.write_text(json.dumps(data),encoding='utf-8')

    def report(self,*extra):
        return self.run_cli('final_report','--original',self.original,'--revised',self.revised,
                            '--consistency',self.consistency,'--review',self.review,
                            '--out',self.d/'report.html','--json',self.d/'report.json',*extra)

    def test_complete_local_workflow(self):
        self.prepare_evidence()
        p=self.report()
        self.assertEqual(p.returncode,0,p.stderr)
        r=json.loads((self.d/'report.json').read_text(encoding='utf-8'))
        self.assertEqual(r['status'],'PASS')
        self.assertEqual(r['checks']['style']['status'],'NOT_RUN')
        self.assertEqual(r['checks']['queries']['status'],'NOT_RUN')

    def test_stale_consistency_rejected(self):
        self.prepare_evidence()
        self.put('revised.txt','We evaluated the method on 3 datasets.')
        p=self.report()
        self.assertEqual(p.returncode,2,p.stdout+p.stderr)

    def test_empty_consistency_rejected(self):
        self.prepare_evidence()
        self.consistency.write_text('{}',encoding='utf-8')
        self.assertEqual(self.report().returncode,2)

    def test_failed_semantic_review_blocks_pass(self):
        self.prepare_evidence()
        data=json.loads(self.review.read_text(encoding='utf-8'))
        data['claims_and_limitations']='FAIL'
        self.review.write_text(json.dumps(data),encoding='utf-8')
        self.assertEqual(self.report().returncode,1)

    def test_requested_style_missing_is_incomplete(self):
        self.prepare_evidence()
        self.assertEqual(self.report('--require-style').returncode,3)

    def test_style_pass_string_is_not_evidence(self):
        self.prepare_evidence()
        self.assertEqual(self.report('--require-style','--style-result','PASS').returncode,3)

    def test_requested_query_threshold_blocks_pass(self):
        self.prepare_evidence()
        self.assertEqual(self.report('--queries-before','10','--queries-after','9','--min-query-drop','0.6').returncode,1)

    def test_zero_baseline_not_fabricated_as_full_drop(self):
        self.prepare_evidence()
        self.assertEqual(self.report('--queries-before','0','--queries-after','0','--min-query-drop','0.6').returncode,3)

    def test_unfinished_plan_is_incomplete(self):
        self.prepare_evidence()
        self.assertEqual(self.report('--plan-total','4','--plan-done','3').returncode,3)

    def test_negative_counts_are_rejected(self):
        self.prepare_evidence()
        self.assertEqual(self.report('--plan-total','4','--plan-done','-1').returncode,2)

    def test_docx_table_included_in_fidelity_check(self):
        o=self.d/'original.docx'
        xml=('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
             '<w:body><w:p><w:r><w:t>We evaluated the model.</w:t></w:r></w:p>'
             '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Accuracy 95.0% [1].</w:t></w:r></w:p>'
             '</w:tc></w:tr></w:tbl></w:body></w:document>')
        with zipfile.ZipFile(o,'w') as z:
            z.writestr('word/document.xml',xml)
        p=self.run_cli('reduction_check','--original',o,
                       '--revised',self.put('revised.txt','We evaluated the model.'),'--json',self.d/'fid.json')
        self.assertEqual(p.returncode,1,p.stderr)
        data=json.loads((self.d/'fid.json').read_text(encoding='utf-8'))
        self.assertIn('95.0%',data['numbers_missing'])
        self.assertIn('[1]',data['citations_missing'])

    def test_scan_does_not_require_rhetorical_questions(self):
        text='本研究采用既定的实验流程。实验使用相同的训练条件。各组共享相同的预处理步骤。结果在表格中完整列出。模型参数保持一致。测试采用独立的数据。误差按预定方法计算。结论仅适用于当前条件。'
        data=helpers.module('ai_scan').analyze(text)
        self.assertFalse(any('人味' in flag or '疑问句' in flag for flag in data['candidate_flags']))

    def test_scan_does_not_count_substrings_as_keywords(self):
        data=helpers.module('ai_scan').analyze('An overleverage measure was recorded in this sentence.')
        self.assertNotIn('leverage',data['lexicon_layer']['phrase_counts'])

    def test_scan_candidates_feed_plan(self):
        text='此外，我们保留既定实验流程。此外，我们核对输入材料。此外，我们比较输出结果。'
        original=self.put('o.txt',text)
        p=self.run_cli('ai_scan','--input',original,'--json',self.d/'scan.json')
        self.assertEqual(p.returncode,0,p.stderr)
        p=self.run_cli('rewrite_plan','--original',original,'--scan',self.d/'scan.json','--out',self.d/'plan.md')
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertIn('我们核对输入材料', (self.d/'plan.md').read_text(encoding='utf-8'))

    def test_stale_scan_is_rejected_by_plan(self):
        original=self.put('o.txt','此外，实验保持既定流程。')
        p=self.run_cli('ai_scan','--input',original,'--json',self.d/'scan.json')
        self.assertEqual(p.returncode,0,p.stderr)
        self.put('o.txt','然而，实验保持既定流程。')
        p=self.run_cli('rewrite_plan','--original',original,'--scan',self.d/'scan.json','--out',self.d/'plan.md')
        self.assertEqual(p.returncode,2)

    def test_cross_sentence_hit_is_not_silently_dropped(self):
        original=self.put('o.txt','Alpha is stable. Beta remains unchanged.')
        hits=self.put('hits.tsv','stable. Beta\tTest source')
        p=self.run_cli('rewrite_plan','--original',original,'--hits',hits,'--out',self.d/'plan.md')
        self.assertEqual(p.returncode,2)

    def test_style_profile_and_check_roundtrip(self):
        text='We train, test, and compare the model on 3 datasets.'
        sample=self.put('sample.txt',text)
        p=self.run_cli('learn_style','learn','--inputs',sample,'--out',self.d/'profile.json')
        self.assertEqual(p.returncode,0,p.stderr)
        profile=json.loads((self.d/'profile.json').read_text(encoding='utf-8'))
        self.assertTrue(profile['low_confidence'])
        self.assertGreater(profile['puncts'][','],0)
        p=self.run_cli('learn_style','check','--profile',self.d/'profile.json','--input',sample,'--json',self.d/'style.json')
        self.assertEqual(p.returncode,1,p.stderr)
        data=json.loads((self.d/'style.json').read_text(encoding='utf-8'))
        self.assertEqual(data['verdict'],'WARN')

    def test_empty_style_input_is_error(self):
        sample=self.put('sample.txt','We compare several models.')
        p=self.run_cli('learn_style','learn','--inputs',sample,'--out',self.d/'profile.json')
        self.assertEqual(p.returncode,0,p.stderr)
        p=self.run_cli('learn_style','check','--profile',self.d/'profile.json','--input',self.put('empty.txt',''))
        self.assertEqual(p.returncode,2)

    def test_english_queries_are_case_insensitive(self):
        p=self.run_cli('build_queries','--input',self.put('o.txt','This DATASET is defined as a controlled collection.'),
                       '--out',self.d/'queries.md','--json',self.d/'queries.json')
        self.assertEqual(p.returncode,0,p.stderr)
        data=json.loads((self.d/'queries.json').read_text(encoding='utf-8'))
        self.assertEqual(len(data['candidates']),1)

    def test_fidelity_handles_utf8_bom(self):
        o=self.d/'bom.txt'
        o.write_bytes(b'\xef\xbb\xbfWe used 3 datasets.')
        p=self.run_cli('reduction_check','--original',o,'--revised',self.put('r.txt','We used 3 datasets.'))
        self.assertEqual(p.returncode,0,p.stderr)

    def test_all_entrypoints_help(self):
        for name in ('ai_scan','build_queries','build_whitelist','consistency_check','final_report',
                     'learn_style','make_report','reduction_check','rewrite_plan'):
            with self.subTest(script=name):
                self.assertEqual(self.run_cli(name,'--help').returncode,0)

if __name__=='__main__':
    unittest.main(verbosity=2)
