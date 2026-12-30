import tempfile
import unittest
from pathlib import Path

from test_scripts import LIGHT_HEADER, light_row, markdown_table, build_excel, load_workbook
from manual_check import hints


class ManualTest(unittest.TestCase):
    def test_style_and_export(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'cases.md'
            row = light_row()
            row[4:8] = ['已开局', '-', '1. 点暂停<br>2. 点继续', '2.1 暂停窗关闭<br/>2.2 角色继续移动']
            row[8:] = ['未关闭', '失败']
            path.write_text(markdown_table(LIGHT_HEADER, [row]))
            self.assertEqual(list(hints(directory)), [])
            output = Path(directory) / 'out.xlsx'
            build_excel(directory, output, all_tables=True)
            sheet = load_workbook(output).active
            self.assertEqual(sheet['H2'].value, '2.1 暂停窗关闭\n2.2 角色继续移动')
            self.assertEqual([sheet['I2'].value, sheet['J2'].value], row[8:])
            row[4:8] = ['前置条件同 A-999', '值一<br>值二', '点暂停', '3. 正常']
            path.write_text(markdown_table(LIGHT_HEADER, [row]))
            self.assertEqual(len(list(hints(directory))), 4)
            path.write_text(markdown_table(['编号', '用例标题'], [['A_1', '自定义']]))
            self.assertEqual(list(hints(directory)), [])
