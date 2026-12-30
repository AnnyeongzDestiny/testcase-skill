"""Optional, read-only hints for the default manual case style."""
import argparse
import os
import re
from collections import Counter

from schema import iter_case_md_files, parse_md_tables, is_case_table, resolve_schema

NUMBER = re.compile(r'^(\d+(?:\.\d+)?)(?:[.、．)]\s*|\s+)(.+)$')


def read_cases(directory):
    for name in iter_case_md_files(directory):
        for table in parse_md_tables(os.path.join(directory, name)):
            if not is_case_table(table.header):
                continue
            layout = resolve_schema(table.header)
            for row in table.rows:
                if len(row.cells) != len(table.header) or layout.duplicate_aliases:
                    raise ValueError(f'{name}:{row.source_line} 请先修复表结构')
                yield layout.schema_name, {k: row.cells[i] for k, i in layout.indices.items()}


def items(value):
    for line in re.split(r'<br\s*/?>|\n', value, flags=re.I):
        if line.strip():
            match = NUMBER.match(line.strip())
            yield match.groups() if match else ('', line.strip())


def hints(directory):
    cases = list(read_cases(directory))
    counts = Counter(row['用例编号'] for _, row in cases)
    for schema, row in cases:
        if not schema:
            continue
        key = row['用例编号']
        steps = set()
        for field in ('前置条件', '测试数据', '操作步骤', '预期结果'):
            lines = list(items(row[field]))
            numbers = [n for n, _ in lines if n]
            if len(numbers) != len(set(numbers)) or (len(lines) > 1 and len(numbers) < len(lines)):
                yield f'{key} {field} 多项请逐行编号并避免重号'
            if field == '操作步骤':
                steps = set(numbers or ['1'])
            for number, body in lines:
                if body in ('同上', '与上一条一致'):
                    yield f'{key} {field} 请引用稳定编号'
                ref = re.fullmatch(r'(?:前置条件|测试数据)同\s*([\w-]+)[。]?', body)
                if ref and (counts[ref[1]] != 1 or ref[1] == key):
                    yield f'{key} {field} 引用无效 {ref[1]}'
                if field == '预期结果':
                    if number and number.split('.')[0] not in steps:
                        yield f'{key} 预期 {number} 找不到步骤'
                    if not number and len(steps) > 1:
                        yield f'{key} 请标明预期对应步骤'
                    if body.rstrip('。') in ('正常', '成功', '无异常', '符合配置', '正确'):
                        yield f'{key} 请写出可观察结果'


def draft_hints(directory, exclude=(), config_ids=()):
    """Read-only prompts for this delivery. Never infer product scope from words."""
    seen = set()
    titles = {}
    for name in iter_case_md_files(directory):
        for table in parse_md_tables(os.path.join(directory, name)):
            if not is_case_table(table.header):
                continue
            layout = resolve_schema(table.header)
            if not layout.schema_name:
                continue
            for row in table.rows:
                values = {k: row.cells[i] for k, i in layout.indices.items()}
                key = values['用例编号']
                seen.add(key)
                where = f'{name}:{row.source_line} {key}'
                title = values['用例标题'].strip()
                if title in ('验证正常', '异常处理', '功能验证', '正常流程', '配置验证',
                             key, values['所属模块']) or re.fullmatch(
                        r'[\w.]+\s*=\s*(?:true|false|\d+)', title, re.I):
                    yield f'{where} 标题未交代行为，请写对象、条件与可见变化'
                if title in titles:
                    yield f'{where} 与 {titles[title]} 同标题，请核对差异或合并'
                titles[title] = key
                data = values['测试数据'].strip()
                if key in config_ids and (data in ('', '-', '修改配置', '按配置', '合法配置')
                        or re.fullmatch(r'[\w.]+\s*(?:切为|改为|→|->|=)\s*[\w.]+', data)):
                    yield f'{where} 配置数据仅有占位或裸值，请补环境、字段、前后值与生效操作'
                for term in exclude:
                    if not term.strip():
                        continue
                    hits = [k for k, v in values.items()
                            if k not in ('实际结果', '结果', '用例编号')
                            and term.casefold() in v.casefold()]
                    if hits:
                        yield f'{where} {"/".join(hits)} 含本轮排除词 {term}，请复核依赖和通用判据'
    for key in sorted(set(config_ids) - seen):
        yield f'{key} 未找到配置用例，请复核定号和检查清单'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory')
    parser.add_argument('--draft', action='store_true')
    parser.add_argument('--exclude', action='append', default=[])
    parser.add_argument('--config-id', action='append', default=[])
    args = parser.parse_args()
    if args.draft or args.exclude or args.config_id:
        for hint in draft_hints(args.directory, args.exclude, args.config_id):
            print('提示', hint)
    for hint in hints(args.directory):
        print('提示', hint)
