"""Cross-check reviewed TP evidence. Never infer coverage from text similarity."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from manual_check import read_cases, items
from schema import parse_br_refs, parse_md_tables
from validate import parse_br_source

COLUMNS = ('测试点ID', '关联BR', '前提与触发', '可观察预期', '证据定位')


def catalog(path):
    definitions, _ = parse_br_source(path)
    points = {}
    for table in parse_md_tables(path):
        if '测试点ID' not in table.header or '可观察预期' not in table.header:
            continue
        if any(table.header.count(k) != 1 for k in COLUMNS):
            raise ValueError(f'测试点表头异常 L{table.header_line}')
        for row in table.rows:
            values = dict(zip(table.header, row.cells))
            if len(row.cells) != len(table.header) or not all(values.get(k) for k in COLUMNS):
                raise ValueError(f'测试点字段不全 L{row.source_line}')
            point = values['测试点ID']
            refs = parse_br_refs(values['关联BR'])
            if point in points or not refs or set(refs) - definitions.keys():
                raise ValueError(f'测试点重复或关联无效 {point}')
            points[point] = values
    if not points:
        raise ValueError('未找到原子测试点')
    return definitions, points


def anchor(row, location):
    field = {'步': '操作步骤', '预': '预期结果'}.get(location[:1])
    if not field or not location[1:]:
        raise ValueError(f'定位格式错误 {location}')
    lines = list(items(row[field]))
    matched = [body for n, body in lines if (n or ('1' if len(lines) == 1 else '')) == location[1:]]
    if len(matched) != 1:
        raise ValueError(f"定位不存在或不唯一 {row['用例编号']} {location}")
    return matched[0]


def audit(source, directory, links, limit=None, scope=None):
    definitions, points = catalog(source)
    used = {br for p in points.values() for br in parse_br_refs(p['关联BR'])}
    if not isinstance(links, list):
        raise ValueError('需提供 JSON 数组')
    if scope is not None:
        if not scope.strip() or any(not item.get('范围', '').strip() for item in points.values()):
            raise ValueError('按范围核对时每个原子点必须明确范围')
        points = {k: v for k, v in points.items() if v['范围'] == scope}
        if not points:
            raise ValueError('指定范围无测试点')
        if any(item['状态'] == '范围外' for item in links):
            raise ValueError('不可用范围外跳过已选判据')
    cases = {}
    for _, row in read_cases(directory):
        key = row['用例编号']
        if key in cases or not key:
            raise ValueError(f'编号重复或为空 {key}')
        if set(parse_br_refs(row.get('关联BR', ''))) - definitions.keys():
            raise ValueError(f'未知BR {key}')
        cases[key] = row
    if not cases or (limit is not None and len(cases) > limit):
        raise ValueError(f'用例为空或超限 {len(cases)}')
    forward = defaultdict(list)
    reverse = {k: [] for k in cases}
    statuses = {}
    for link in links:
        point, status, reason = link['点'], link['状态'], link['依据']
        if point not in points or not reason.strip() or status not in ('完整','部分','冲突','缺失','推导','范围外'):
            raise ValueError(f'无效追溯 {point}')
        if statuses.setdefault(point, status) != status:
            raise ValueError(f'同一点需统一复核结论 {point}')
        if status in ('缺失','范围外') or (status == '冲突' and not link.get('用例')):
            if link.get('用例') or link.get('定位'):
                raise ValueError(f'无用例状态不可挂接 {point}')
            forward[point].append(link)
            continue
        key, location = link['用例'], link['定位']
        row = cases[key]
        refs = parse_br_refs(points[point]['关联BR'])
        if '关联BR' in row and not set(refs).issubset(parse_br_refs(row['关联BR'])):
            raise ValueError(f'BR 不匹配 {point} {key}')
        body = anchor(row, location)
        if status == '完整':
            if not location.startswith('预') or any(x in body for x in ('待确认','待定','未明确')):
                raise ValueError(f'完整需确定预期 {point}')
            anchor(row, '步' + location[1:].split('.')[0])
        entry = dict(link, 原文=body)
        forward[point].append(entry)
        reverse[key].append(entry)
    for point in points:
        statuses.setdefault(point, '缺失')
        if not forward[point]:
            forward[point].append({'状态':'缺失', '依据':'未映射'})
    return {'状态统计': dict(Counter(statuses.values())), '无测试点BR': sorted(definitions.keys()-used),
            '无定位用例': [key for key in cases if not reverse[key]],
            '逐点': {p: dict(info, 映射=forward[p]) for p, info in points.items()}, '反查': reverse}


def comparison(previous, current, core):
    """Queue evidence for review without assuming stable IDs prove equivalence."""
    review = []
    for key, old in previous['逐点'].items():
        new = current['逐点'].get(key)
        old_status = old['映射'][0]['状态']
        priority = bool(core.intersection(parse_br_refs(old['关联BR'])))
        if new:
            priority |= bool(core.intersection(parse_br_refs(new['关联BR'])))
        if not priority and old_status != '完整':
            continue
        if not new:
            reason = '旧点未匹配'
        elif any(old[k] != new[k] for k in COLUMNS):
            reason = '来源或条件变化，需人工对齐'
        elif old_status == '完整' and new['映射'][0]['状态'] != '完整':
            reason = '原完整点降级'
        else:
            reason = '复核前提与判据'
        review.append(dict(点=key, 核心=priority, 复核=reason, 旧=old, 新=new))
    return sorted(review, key=lambda item: not item['核心'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('directory')
    parser.add_argument('links', type=Path)
    parser.add_argument('--scope', help='仅核对已人工分拆标注的指定范围')
    parser.add_argument('--limit', type=int)
    parser.add_argument('--previous', type=Path, help='旧版反查 JSON，仅列复核提示')
    args = parser.parse_args()
    try:
        report = audit(args.source, args.directory, json.loads(args.links.read_text(encoding='utf-8')), args.limit, args.scope)
        if args.previous:
            previous = json.loads(args.previous.read_text(encoding='utf-8'))
            if args.scope is not None:
                previous['逐点'] = {k: v for k, v in previous['逐点'].items()
                                  if k in report['逐点'] and v.get('范围') == args.scope}
            report['历史复核'] = comparison(previous, report, parse_br_source(args.source)[1])
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError, TypeError, IndexError, AttributeError) as exc:
        parser.error(f'追溯输入错误 {exc}')
