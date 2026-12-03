"""Small software regressions for publication semantics, not research outcomes."""
import csv
import json
import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]/'scripts'))
from analyze_results import money,percent,selected_rows
from analysis_plots import dollar,error_bars
from publication_integrity import MIGRATION_PATH, PublicationIntegrity, sha
from verify_results import numeric_rows


class AnalysisTests(unittest.TestCase):
    def test_cent_labels_are_exact_above_float_integer_limit(self):
        self.assertEqual(money(9007199254740993),'90,071,992,547,409.93')
        self.assertEqual(dollar(9007199254740993),'90,071,992,547,409.93')
        self.assertEqual(money(None),'NA / blocked')
        self.assertEqual(percent(1,0),'NA')
        self.assertEqual(percent(0,100),'0.000000%')

    def test_saved_blocked_cell_stays_missing_not_zero(self):
        ints=['estimate_cents','oracle_cents','error_cents','absolute_error_cents',
              'candidate_row_count','candidate_unique_rows','oracle_row_count','scope_rows','matched_rows','unmatched_rows']
        row={k:'' for k in ints};row.update(oracle_cents='123',oracle_row_count='1',scope_rows='1')
        row.update(consumer='promotion',metric='C3',grain='all',group_key='all',
                   missing_candidate='False',extra_candidate='False',mismatch='',
                   absolute_relative_error='',publication_status='blocked')
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'result.csv'
            with p.open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=list(row));w.writeheader();w.writerow(row)
            self.assertIsNone(numeric_rows(p)[0]['estimate_cents'])
            self.assertIsNone(numeric_rows(p)[0]['mismatch'])
            self.assertIsNone(selected_rows(p)[0]['error_cents'])
            self.assertEqual(selected_rows(p)[0]['oracle_cents'],123)

    def test_zero_and_blocked_figure_exports_valid_png_and_svg(self):
        rows=[{'variant':v,'metric':m,'error_cents':None if v=='C' else 0}
              for v in ['A_direct','A_exists','B','C'] for m in ['S1','C3']]
        with tempfile.TemporaryDirectory() as tmp:
            stem=Path(tmp)/'figure'
            error_bars(stem,rows,{'rows':1,'zip_sha256':'0'*64})
            data=stem.with_suffix('.png').read_bytes()
            self.assertEqual(data[:8],b'\x89PNG\r\n\x1a\n')
            self.assertEqual(struct.unpack('>II',data[16:24]),(1200,675))
            self.assertTrue(ET.parse(stem.with_suffix('.svg')).getroot().tag.endswith('svg'))


class PublicationIntegrityTests(unittest.TestCase):
    def test_revision_requires_exact_registration_and_file_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            registration = root/'run.json'
            registration.write_text('archived registration')
            revised = root/'protocol.json'
            revised.write_text('registered specification')
            before = sha(revised)
            revised.write_text('edited specification')
            after = sha(revised)
            migration = root/MIGRATION_PATH
            migration.parent.mkdir()
            migration.write_text(json.dumps({
                'historical_registrations': {'run.json': sha(registration)},
                'revised_files': {'protocol.json': {'before_sha256': before, 'after_sha256': after}},
                'renamed_paths': {'design.json': 'protocol.json', 'old-results': 'results'},
            }))
            (root/'results').mkdir()
            result = root/'results'/'summary.json'
            result.write_text('original summary')
            archived = PublicationIntegrity(root, registration)
            self.assertEqual(archived.match('design.json', before), 'recorded_publication_revision')
            self.assertIsNone(archived.match('design.json', '0'*64))
            self.assertEqual(archived.match('old-results/summary.json', sha(result)), 'registered_bytes')
            self.assertIsNone(archived.match('old-results-extra/summary.json', sha(result)))
            other = root/'another_run.json'
            other.write_bytes(registration.read_bytes())
            self.assertIsNone(PublicationIntegrity(root, other).match('design.json', after))
            registration.write_text('new registration')
            active = PublicationIntegrity(root, registration)
            self.assertIsNone(active.match('protocol.json', before))
            self.assertEqual(active.match('protocol.json', after), 'registered_bytes')
            revised.write_text('unexpected edit')
            self.assertIsNone(archived.match('design.json', before))


if __name__=='__main__':unittest.main()
