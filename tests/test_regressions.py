"""在修改前后运行同一组真实行为回归。"""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(os.environ.get('SKILL_ROOT', Path(__file__).resolve().parents[1])).resolve()
SCRIPTS = ROOT / 'scripts'

def module(name):
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + '.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

class Regressions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)

    def put(self, name, value):
        p = self.d / name
        p.write_text(value, encoding='utf-8')
        return str(p)

    def run_cli(self, name, *args):
        env = dict(os.environ, PYTHONUTF8='1')
        return subprocess.run([sys.executable, str(SCRIPTS / (name + '.py')), *map(str, args)],
                              cwd=self.d, capture_output=True, text=True, encoding='utf-8', env=env)

    def check(self, orig, rev, *extra):
        out = self.d / 'r.json'
        p = self.run_cli('reduction_check', '--original', self.put('o.txt', orig),
                         '--revised', self.put('r.txt', rev), '--json', out, *extra)
        self.assertTrue(out.exists(), p.stderr)
        return p, json.loads(out.read_text(encoding='utf-8'))

    def test_unchanged_text_is_zero_changed(self):
        text = 'We evaluated the proposed method using a carefully controlled experimental protocol.'
        _, r = self.check(text, text)
        self.assertEqual(r['changed_ratio'], 0.0)

    def test_single_digit_change_is_detected(self):
        p, r = self.check('We used 3 datasets.', 'We used 4 datasets.')
        self.assertTrue(r['numbers_missing'])
        self.assertEqual(p.returncode, 1)

    def test_chinese_adjacent_number_change_is_detected(self):
        _, r = self.check('共3个数据集，采样频率为12kHz。', '共4个数据集，采样频率为12kHz。')
        self.assertEqual(r['verdict'], 'FAIL')

    def test_whitelist_creates_nested_output(self):
        p=self.run_cli('build_whitelist','--input',self.put('o.txt','WDCNN is used. WDCNN is tested.'),
                       '--out',self.d/'nested'/'whitelist.md')
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertTrue((self.d/'nested'/'whitelist.md').exists())

    def test_precision_change_is_detected(self):
        _, r = self.check('Accuracy was 95.00%.', 'Accuracy was 95.0%.')
        self.assertTrue(r['numbers_missing'])

    def test_sign_change_is_detected(self):
        _, r = self.check('The bias was -0.5.', 'The bias was 0.5.')
        self.assertTrue(r['numbers_missing'])

    def test_spaced_sign_change_is_detected(self):
        _, r = self.check('The bias was − 0.5.', 'The bias was + 0.5.')
        self.assertEqual(r['verdict'], 'FAIL')

    def test_unit_spacing_does_not_change_value(self):
        p, r = self.check('The measured voltage was 12mV.', 'The measured voltage was 12 mV.')
        self.assertEqual(r['verdict'], 'PASS')
        self.assertEqual(p.returncode,0)

    def test_unit_change_is_detected(self):
        _, r = self.check('We sampled at 12 kHz.', 'We sampled at 12 Hz.')
        self.assertEqual(r['verdict'], 'FAIL')

    def test_repeated_citation_loss_is_detected(self):
        _, r = self.check('One result [1]. Another result [1].', 'Both results [1].')
        self.assertTrue(r['citations_missing'])

    def test_added_number_is_detected(self):
        _, r = self.check('We evaluated the model.', 'We evaluated the model on 3 datasets.')
        self.assertEqual(r['verdict'], 'FAIL')

    def test_empty_revision_is_failure(self):
        p, r = self.check('The method gives a useful baseline.', '')
        self.assertNotEqual(r['verdict'], 'PASS')
        self.assertNotEqual(p.returncode, 0)

    def test_missing_xref_is_failure(self):
        p = self.run_cli('consistency_check', '--original', self.put('o.txt','See Figure 2.'),
                         '--revised', self.put('r.txt','See the result.'), '--json', self.d/'c.json')
        self.assertEqual(p.returncode, 1)

    def test_missing_whitelist_term_is_failure(self):
        p = self.run_cli('consistency_check', '--original', self.put('o.txt','We evaluated WDCNN.'),
                         '--revised', self.put('r.txt','We evaluated the model.'),
                         '--whitelist', self.put('w.md','- [x] `WDCNN`'), '--json', self.d/'c.json')
        self.assertEqual(p.returncode, 1)

    def test_short_sentence_can_be_planned(self):
        p = self.run_cli('rewrite_plan','--original',self.put('o.txt','近年来，该方法受到广泛关注。'), '--out',self.d/'plan.md')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('近年来，该方法受到广泛关注。', (self.d/'plan.md').read_text(encoding='utf-8'))

    def test_style_counts_english_commas(self):
        r = module('learn_style').extract('We train, test, and compare the models.')
        self.assertGreater(r['puncts'][','], 0)

    def test_diff_preserves_spaces(self):
        html = module('make_report').diff_html('We test the method.', 'We test this method.')
        self.assertIn('We test ', html)

    def test_diff_has_two_cells_when_paragraph_added(self):
        html = module('make_report').diff_html('', 'New paragraph.')
        self.assertEqual(html.count('<td'), 2)

    def test_report_does_not_claim_complete_when_checks_missing(self):
        text='The method was evaluated using a controlled experimental protocol.'
        p = self.run_cli('final_report', '--original',self.put('o.txt',text), '--revised',self.put('r.txt',text),
                         '--out',self.d/'report.html')
        self.assertNotEqual(p.returncode, 0)
        content=(self.d/'report.html').read_text(encoding='utf-8')
        self.assertNotIn('总判定：可以交付', content)

    def test_failed_query_check_blocks_complete_report(self):
        text='The method was evaluated using a controlled experimental protocol.'
        p=self.run_cli('final_report','--original',self.put('o.txt',text),'--revised',self.put('r.txt',text),
                       '--out',self.d/'report.html','--queries-before','10','--queries-after','10')
        self.assertNotEqual(p.returncode, 0)

if __name__ == '__main__':
    unittest.main(verbosity=2)
