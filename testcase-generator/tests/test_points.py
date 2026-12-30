import tempfile
import unittest
from pathlib import Path

from test_scripts import FULL_HEADER, full_row, markdown_table, build_excel, validate
from point_trace import audit, COLUMNS


class TraceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.directory = self.root / 'cases'
        self.directory.mkdir()
        self.source = self.root / 'prd.md'
        self.source.write_text(markdown_table(['BR编号', '优先级'], [['BR-001','P0'],['BR-002','P1']]) +
                               '\n\n' + markdown_table(list(COLUMNS), [
                                   ['TP-A','BR-001','点击','背包多一件','段一'],
                                   ['TP-B','BR-002','取消','金币不变','段二']]))
        self.path = self.directory / 'a.md'
        self.row = full_row()
        self.row[7:9] = ['点购买', '背包多一件']
        self.link = {'点':'TP-A','状态':'完整','依据':'购买后背包增量','用例':self.row[0],'定位':'预1'}
        self.path.write_text(markdown_table(FULL_HEADER,[self.row]))

    def test_single_and_multitable(self):
        self.path.write_text(self.path.read_text()+'\n\n'+markdown_table(FULL_HEADER,[full_row('SHOP-002')]))
        result = validate.validate_file(str(self.path),'full',{})
        self.assertFalse(result.errors)
        exported = build_excel(self.directory, self.root/'out.xlsx', all_tables=True)
        self.assertEqual(result.case_count, exported['total_cases'])
        data = audit(self.source,self.directory,[self.link],2)
        self.assertEqual(data['状态统计'], {'完整':1,'缺失':1})
        self.assertEqual(data['无定位用例'], ['SHOP-002'])
        self.assertEqual(data['反查'][self.row[0]][0]['原文'],'背包多一件')
        with self.assertRaises(ValueError):
            audit(self.source,self.directory,[self.link],1)

    def test_reject_bad_links_and_uncertainty(self):
        for delta in [dict(点='TP-B'),dict(点='X'),dict(定位='预2'),dict(定位='步1'),dict(依据='')]:
            with self.assertRaises(ValueError):
                audit(self.source,self.directory,[dict(self.link,**delta)])
        self.row[8]='待确认是否多一件'
        self.path.write_text(markdown_table(FULL_HEADER,[self.row]))
        with self.assertRaises(ValueError):
            audit(self.source,self.directory,[self.link])
        for status in ('部分','冲突','推导'):
            data = audit(self.source,self.directory,[dict(self.link,状态=status)])
            self.assertEqual(data['状态统计'],{status:1,'缺失':1})
        self.row[8]='1. 正常'
        self.path.write_text(markdown_table(FULL_HEADER,[self.row]))
        self.assertTrue(validate.validate_file(str(self.path),'full',{}).errors)

    def test_partial_and_exclusion(self):
        links = [dict(self.link, 状态='部分', 定位='步1'),
                 {'点':'TP-B', '状态':'范围外', '依据':'仅测购买'}]
        self.assertEqual(audit(self.source,self.directory,links)['状态统计'],{'部分':1,'范围外':1})
        for steps in ['<br>', '点购买<br>返回背包']:
            self.row[7] = steps
            self.path.write_text(markdown_table(FULL_HEADER,[self.row]))
            self.assertTrue(validate.validate_file(str(self.path),'full',{}).errors)

    def test_compare_old_evidence(self):
        from point_trace import comparison
        old = audit(self.source, self.directory, [self.link])
        new = audit(self.source, self.directory, [])
        queue = comparison(old, new, {'BR-002'})
        self.assertEqual([x['点'] for x in queue], ['TP-B', 'TP-A'])
        self.assertEqual(queue[1]['复核'], '原完整点降级')
        self.assertEqual(queue[1]['旧']['映射'][0]['原文'], '背包多一件')
        self.assertEqual(comparison(old, old, set())[0]['复核'], '复核前提与判据')
        new['逐点']['TP-A']['前提与触发'] = '换入口'
        self.assertIn('人工对齐', comparison(old, new, set())[0]['复核'])
        del new['逐点']['TP-A']
        self.assertEqual(comparison(old, new, set())[0]['复核'], '旧点未匹配')

    def test_parameter_groups_keep_distinct_evidence(self):
        from decimal import Decimal, ROUND_HALF_UP
        from openpyxl import load_workbook
        from manual_check import hints
        from point_trace import anchor
        groups = [(10, 3, 15), (10, 4, 16), (49, 4, 50)]
        self.row[5:9] = ['已打开领取页，每组重载对应存档',
                         '<br>'.join(f'{i}. 余额{a}，基数{b}' for i,(a,b,_) in enumerate(groups,1)),
                         '1. 分组点领取，打开钱包',
                         '<br>'.join(f'1.{i} 第{i}组余额为{c}' for i,(_,_,c) in enumerate(groups,1))]
        self.path.write_text(markdown_table(FULL_HEADER, [self.row]))
        self.assertFalse(validate.validate_file(str(self.path),'full',{}).errors)
        self.assertFalse(list(hints(self.directory)))
        output = self.root / 'group.xlsx'
        self.assertEqual(build_excel(self.directory,output,all_tables=True)['total_cases'],1)
        values = list(load_workbook(output).active.values)
        exported = dict(zip(*values))
        for i,(start,base,end) in enumerate(groups,1):
            delta = (Decimal('1.5') * base).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
            self.assertEqual(min(50, start+delta),end)
            self.assertEqual(anchor(exported,f'预1.{i}'), f'第{i}组余额为{end}')
        for wrong in (lambda b: 1, lambda b: b, lambda b: int(b*1.5), lambda b: round(b*1.5)):
            self.assertEqual(min(50,49+wrong(4)),50)
            self.assertTrue(any(min(50,a+wrong(b)) != c for a,b,c in groups))

    def test_scoped_mixed_rule(self):
        rows = [['A','BR-001','完成','背包多一件','一','功能'],
                ['B','BR-001','完成','发送一次','一','埋点'],
                ['C','BR-001','重开','道具仍在','二','功能']]
        self.source.write_text(markdown_table(['BR编号','优先级'], [['BR-001','P0']]) +
                               '\n\n' + markdown_table([*COLUMNS,'范围'], rows))
        link = dict(self.link, 点='A')
        result = audit(self.source, self.directory, [link], scope='功能')
        self.assertEqual(result['状态统计'], {'完整':1, '缺失':1})
        self.assertEqual(set(result['逐点']), {'A','C'})
        self.assertEqual(audit(self.source, self.directory, [], scope='埋点')['状态统计'], {'缺失':1})
        for extra in [dict(link,点='B'), dict(点='C',状态='范围外',依据='超限')]:
            with self.assertRaises(ValueError):
                audit(self.source, self.directory, [link,extra], scope='功能')
        self.row[8] = '发送一次'
        self.path.write_text(markdown_table(FULL_HEADER,[self.row]))
        event = dict(link,点='B',依据='次数')
        self.assertEqual(audit(self.source,self.directory,[event],scope='埋点')['状态统计'],{'完整':1})

    def test_unclassified_source_requires_review(self):
        with self.assertRaises(ValueError):
            audit(self.source, self.directory, [self.link], scope='功能')
