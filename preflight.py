"""Read-only checks for the game workflow. Run from any working directory."""
import argparse
import hashlib
from importlib import metadata
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
VERSION = '1.4.0'
SKILLS = ('prd-analysis', 'testcase-generator', 'case-review')
REQUIRED = [f'{s}/SKILL.md' for s in SKILLS] + [
    f'{s}/references/{name}.md'
    for s, names in zip(SKILLS, (
        ('checks', 'reports'),
        ('writing_guide', 'test_data_dictionary', 'testcase_template', 'game-coverage-review'),
        ('evidence', 'game-review')))
    for name in names
] + ['case-review/examples/review-report.md', 'testcase-generator/scripts/README.md',
     'testcase-generator/scripts/requirements.txt'] + [
    f'testcase-generator/scripts/{name}.py' for name in
    ('manual_check', 'validate', 'schema', 'point_trace', 'excel_generator',
     'save_testcases', 'convert_to_md')]
OPTIONAL = {'excel': ('openpyxl', (3, 1, 0)), 'docx': ('python-docx', (1, 0, 0)),
            'pdf': ('pdfplumber', (0, 10, 0)), 'doc': ('pywin32', (306,))}


def inspect(root, extra=(), features=()):
    errors = []
    if sys.version_info < (3, 9):
        errors.append('请使用 Python 3.9 或更新版本')
    for name in REQUIRED:
        path = root / name
        if not path.is_file():
            errors.append(f'缺少 {name}，请重新解压完整同版包')
            continue
        if name.endswith('/SKILL.md'):
            text = path.read_text(encoding='utf-8')
            text = text.split('\n---', 1)[0]
            print(path, VERSION if f'version: "{VERSION}"' in text else '版本异常')
            if f'version: "{VERSION}"' not in text:
                errors.append(f'{name} 版本冲突，请改用同版根目录')
    for base in extra:
        for name in (*SKILLS, 'game-testcase-generator'):
            entry = base / name / 'SKILL.md'
            if entry.is_file() and entry.resolve() not in [(root/s/'SKILL.md').resolve() for s in SKILLS]:
                errors.append(f'同名副本 {entry}，请隔离旧搜索路径或显式指定本包入口')
    manifest = root / 'SHA256SUMS'
    if manifest.is_file():
        for line in manifest.read_text(encoding='utf-8').splitlines():
            digest, _, name = line.partition('  ')
            path = (root/name).resolve()
            if root not in path.parents or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                errors.append(f'校验不符 {name}，请核对原包并重新解压')
    else:
        print('未找到分发清单，仅检查源码结构和版本')
    for feature, (pkg, minimum) in OPTIONAL.items():
        try:
            v = metadata.version(pkg)
            ok = tuple(map(int, re.findall(r'\d+', v)[:len(minimum)])) >= minimum
        except metadata.PackageNotFoundError:
            ok = False
        if feature == 'doc' and sys.platform != 'win32':
            ok = False
        if not ok:
            advice = f"{feature} 需 {pkg}>={'.'.join(map(str, minimum))}"
            if feature == 'doc':
                advice += ' 和 Windows Word，或先另存为 docx'
            if feature in features:
                errors.append(advice)
            else:
                print('可选功能未就绪', advice)
    return errors


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skills-root', type=Path, action='append', default=[])
    parser.add_argument('--require', choices=OPTIONAL, action='append', default=[])
    args = parser.parse_args()
    roots = [Path.home()/s/'skills' for s in ('.agents', '.codex')] + args.skills_root
    problems = inspect(ROOT, roots, args.require)
    for problem in problems:
        print('请处理', problem)
    if problems:
        sys.exit(1)
    print('本地文件预检通过。宿主实际加载路径仍需核对。')
