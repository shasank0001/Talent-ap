"""Checks for evidence validation; these do not assess annotation semantics."""
import copy
import importlib.util
from pathlib import Path
import unittest
import tempfile
from unittest.mock import patch
from contextlib import redirect_stdout
import io
import json
from audit import amounts

spec = importlib.util.spec_from_file_location('tools', Path(__file__).with_name('tools.py'))
tools = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tools)


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.products = tools.catalogue()
        p = cls.products[0]
        cls.row = {
            'question_id': tools.questions('dev')[0]['question_id'],
            'expected_action': 'answer', 'acceptable_product_ids': [p['product_id']],
            'required_facts': [{'product_id': p['product_id'], 'field': 'price_inr', 'value': p['price_inr']}],
            'clarify_candidate_ids': [], 'policy_sections': [],
            'reference_answer': 'Validation fixture only', 'notes': 'Not a semantic answer.'}

    def test_exact_colour_and_material(self):
        result = tools.filtered(self.products, {'sub_category': 'Running Shoes', 'colour': 'blue'})
        self.assertEqual(len(result), 7)
        self.assertTrue(all(p['attributes']['colour'] == 'blue' for p in result))
        self.assertFalse(tools.matches('cotton blend', 'cotton'))

    def test_missing_false_and_zero_are_distinct(self):
        self.assertFalse(tools.matches(None, False))
        self.assertTrue(tools.matches(False, False))
        self.assertTrue(tools.matches(None, {'exists': False}))
        self.assertFalse(tools.same_value(False, 0))

    def test_unknown_fields_fail_closed(self):
        with self.assertRaises(ValueError):
            tools.filtered(self.products, {'colourr': 'blue'})

    def test_budget_and_list_filters(self):
        self.assertTrue(tools.matches(1999, {'lt': 2000}))
        self.assertFalse(tools.matches(2000, {'lt': 2000}))
        self.assertTrue(tools.matches(['S', 'M'], {'contains': 'M'}))

    def test_wrong_price_rejected(self):
        row = copy.deepcopy(self.row)
        self.assertTrue(tools.validate([row], 'dev')['valid'])
        row['required_facts'][0]['value'] += 1
        self.assertFalse(tools.validate([row], 'dev')['valid'])

    def test_missing_attribute_cannot_be_asserted(self):
        row = copy.deepcopy(self.row)
        row['required_facts'][0].update(field='nonexistent_attribute', value=False)
        self.assertFalse(tools.validate([row], 'dev')['valid'])

    def test_duplicates_and_single_candidate_clarification_rejected(self):
        self.assertFalse(tools.validate([self.row, self.row], 'dev')['valid'])
        row = copy.deepcopy(self.row)
        row['expected_action'] = 'clarify'
        row['clarify_candidate_ids'] = row['acceptable_product_ids']
        self.assertFalse(tools.validate([row], 'dev')['valid'])

    def test_policy_boundaries_and_completeness(self):
        policy = tools.sections()
        self.assertEqual(len(policy), 30)
        self.assertNotIn('## 2.', policy['1.7']['text'])
        self.assertFalse(tools.validate([], 'test', True)['valid'])

    def test_save_resume_upsert_and_reject_invalid_update(self):
        with tempfile.TemporaryDirectory() as directory:
            result_dir = Path(directory)
            incoming = result_dir / 'incoming.json'
            row = copy.deepcopy(self.row)
            incoming.write_text(json.dumps(row))
            argv = ['tools.py', 'save', '--split', 'dev', '--input', str(incoming)]
            with patch.object(tools, 'RESULTS', result_dir), patch('sys.argv', argv), redirect_stdout(io.StringIO()):
                self.assertEqual(tools.main(), 0)
                row['notes'] = 'Updated evidence'
                incoming.write_text(json.dumps(row))
                self.assertEqual(tools.main(), 0)
                saved = tools.read_jsonl(tools.output_path('dev'))
                self.assertEqual(len(saved), 1)
                self.assertEqual(saved[0]['notes'], 'Updated evidence')
                self.assertFalse(saved[0]['provenance']['official'])
                original = tools.output_path('dev').read_bytes()
                row['required_facts'][0]['value'] += 1
                incoming.write_text(json.dumps(row))
                self.assertEqual(tools.main(), 1)
                self.assertEqual(tools.output_path('dev').read_bytes(), original)

    def test_currency_audit_handles_prices_and_ignores_measurements(self):
        self.assertEqual(amounts('₹1,299; Rs.449; INR1.2k; 599/-'), {1299, 449, 1200, 599})
        self.assertEqual(amounts('65 W, 17 inch, 20000 mAh'), set())


if __name__ == '__main__':
    unittest.main()
