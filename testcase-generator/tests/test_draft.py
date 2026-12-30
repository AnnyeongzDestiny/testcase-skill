import tempfile
import unittest
from pathlib import Path
from test_scripts import LIGHT_HEADER, light_row, markdown_table
from manual_check import draft_hints


class DraftTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.row = light_row()
        self.row[2] = '开启加速后滑行距离翻倍'

    def check(self, *args):
        (self.root/'a.md').write_text(markdown_table(LIGHT_HEADER,[self.row]))
        return list(draft_hints(self.root,*args))

    def test_local_scope(self):
        self.row[4] = '开启 Jet 测试服'
        self.assertFalse(self.check())
        self.assertIn('前置条件', self.check(['jet'])[0])
        self.assertFalse(self.check(['snow']))
        self.row[4] = '进入训练场'
        self.row[8] = 'Jet 历史记录'
        self.assertFalse(self.check(['jet']))

    def test_title(self):
        for title in ['异常处理', 'boost=true', '验证正常']:
            self.row[2] = title
            self.assertIn('a.md:3 '+self.row[0], self.check()[0])
        self.row[2] = 'HDR 关闭后画面是否恢复原亮度？'
        self.assertFalse(self.check())

    def test_configuration(self):
        self.row[5] = 'FAST切为SLOW'
        self.assertFalse(self.check())
        self.assertIn('字段', self.check([], [self.row[0]])[0])
        self.row[5] = '训练服赛道设置 speed.mode 从 FAST 改为 SLOW，重进'
        self.assertFalse(self.check([], [self.row[0]]))
        self.assertIn('未找到', self.check([], ['X-001'])[0])

    def test_same_title(self):
        other = self.row.copy()
        other[0] = 'RUN-099'
        (self.root/'two.md').write_text(markdown_table(LIGHT_HEADER,[self.row, other]))
        self.assertIn('同标题', list(draft_hints(self.root))[0])
