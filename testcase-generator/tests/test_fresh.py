import tempfile
import unittest
from pathlib import Path
from test_scripts import LIGHT_HEADER, full_row, markdown_table, validate, build_excel, load_workbook


class FreshTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / 'main.md'
        self.rows = []
        for i in (1, 2, 3):
            row = full_row(f'RUN-{i:03d}')
            self.rows.append(row[:3] + row[4:11])
        self.rows[1][1] = '仓库'

    def check(self, fresh=True):
        self.file.write_text(markdown_table(LIGHT_HEADER, self.rows))
        return validate.main([str(self.root), '--schema', 'light'] + (['--fresh'] if fresh else []))

    def test_sequence(self):
        self.assertEqual(self.check(), 0)
        for key in ('RUN-001','RUN-004','ALT-001','ALT-002','RUN-0002'):
            self.rows[1][0] = key
            self.assertEqual(self.check(), 1)
        self.rows[1][0] = 'ALT-001'
        self.assertEqual(self.check(False), 0)
        self.rows[1][0] = 'RUN-002'
        self.rows.reverse()
        self.assertEqual(self.check(), 1)

    def test_history_and_tables(self):
        for i, v in [(8,'余额20'), (9,'通过')]:
            old = self.rows[1][i]
            self.rows[1][i] = v
            self.assertEqual(self.check(), 1)
            self.assertEqual(self.check(False), 0)
            self.rows[1][i] = old
        last = self.rows.pop()
        (self.root/'other.md').write_text(markdown_table(LIGHT_HEADER,[last]))
        self.assertEqual(self.check(), 1)

    def test_question_only(self):
        self.rows[0][7] = '1. 库存增加1<br>1.1 待确认：是否闪烁'
        self.assertEqual(self.check(), 0)
        dest = self.root/'out.xlsx'
        build_excel(self.root,dest)
        value = load_workbook(dest,rich_text=True).active['H2'].value
        self.assertEqual(str(value),'1. 库存增加1\n1.1 待确认：是否闪烁')
        self.assertEqual(str(value[-1]),'待确认：是否闪烁')
        self.assertEqual(value[-1].font.color.rgb,'FFFF0000')

    def test_four_digits_and_header(self):
        self.rows = [[f'RUN-{i:03d}', *self.rows[0][1:]] for i in range(1, 1001)]
        self.assertEqual(self.check(), 0)
        header = LIGHT_HEADER.copy()
        header[1], header[2] = header[2], header[1]
        self.file.write_text(markdown_table(header, self.rows[:1]))
        self.assertEqual(validate.main([str(self.root),'--schema','light','--fresh']),1)
