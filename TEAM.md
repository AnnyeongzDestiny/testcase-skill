# 游戏功能用例团队包 1.4.0

以 1.3.0 的游戏生成规则为基础，统一分析、生成、评审三个入口的发布版本。查看 [变更记录](testcase-generator/CHANGELOG.md)。

## 最短使用步骤

1. 解压到独立目录。用支持读取工作区文件、按相对路径执行 Markdown 指令的 AI 助手打开整个目录。允许本地 Python 命令才能跑脚本。将 [游戏入口](testcase-generator/SKILL.md) 设为该工作区默认指令或固定上下文。若宿主支持技能发现，把本目录作为技能搜索根，保留三个同级目录及全部子文件，重新开启会话。按声明名选择 game-testcase-generator；若宿主要求目录与技能名相同，使用显式文件入口，勿单独改目录名。
2. 请助手显示实际读入的三个 SKILL.md 的路径及 metadata.version，核对它们同根、均为 1.4.0。发现同名旧本时隔离旧搜索路径，或直接固定本包文件。只读预检报告的是磁盘文件，不能替宿主确认实际路由。
3. 附上需求，说 **请给这份游戏需求生成功能测试用例**。无需个人记忆、示例答案、飞书账号或其他项目。只分析用 [需求分析](prd-analysis/SKILL.md)，只评审用 [用例评审](case-review/SKILL.md)。未配置自动发现时复制下面的提示。

> 以当前目录 testcase-generator/SKILL.md 为唯一生成入口，按其相对路径读取同版分析与评审规范。请给这份游戏需求生成功能测试用例。

模型负责提炼规则、设计场景、独立回查原文及修订。默认一张中文十列表，实际结果空、未执行。正文不附内部评分。脚本只验证文件、结构、部分写法及人工建立的证据定位。无执行权限时说明未跑项目。相同版本、模型、原文、范围和模板有助于复现，不能保证措辞、行数或结论完全相同。

## 本地自检

在解压根目录运行，示例按 Python 3.9+ 编写，按本机情况将 python3 换成 python。下列检查只需标准库。预检检查默认的两处常见用户技能目录，可追加 --skills-root 指定其他宿主搜索目录。不自动安装、不修改配置。分发包应含 SHA256SUMS，先对照发送者提供的压缩包哈希，再核验包内文件。

```sh
python3 -B preflight.py
python3 -B testcase-generator/scripts/validate.py examples/game/good --schema light --fresh
python3 -B testcase-generator/scripts/manual_check.py examples/game/good --draft
python3 -B testcase-generator/scripts/point_trace.py examples/game/points.md examples/game/good examples/game/links.json
```

[虚构需求](examples/game/prd.md) 对照 [样表](examples/game/good/桥头.md)。应有三行，首封与第二封顺路观察，重复交信独立判定，重进只有未定部分标记待确认。写法检查无提示，三个已确认目标均可反查，首封亮灯在两条用例中都有证据。审阅时试想重复交信也亮灯的错误实现，只有第二行能识别。实际生成请另用空目录，不要把示例当成项目依据。复杂需求的映射格式、范围和兼容参数见 [脚本说明](testcase-generator/scripts/README.md)。

以下两条分开执行。[坏例](examples/game/bad/反例.md) 应因非 001 起号及继承执行值而返回非零，第二条另提示空泛标题。提示本身不改变退出码。未授权重排的已有表省略 --fresh，不强制改旧号。

```sh
python3 -B testcase-generator/scripts/validate.py examples/game/bad --schema light --fresh
python3 -B testcase-generator/scripts/manual_check.py examples/game/bad --draft
```

## 可选能力

纯文本或 Markdown 可直接阅读。Excel 导出和完整单元测试需 openpyxl>=3.1.0，DOCX 需 python-docx>=1.0.0，文本 PDF 需 pdfplumber>=0.10.0，旧 DOC 需 Windows Word 和 pywin32>=306，或自行另存为 DOCX。扫描件需另行核实文字和图表。可按需在自有虚拟环境安装对应包，或使用 scripts 下的 [依赖清单](testcase-generator/scripts/requirements.txt)。预检可附加 --require excel、docx、pdf 或 doc，逐项重复参数，检查包元数据及平台，不验证 Word 是否安装或授权。导出至新目录，避免覆盖旧文件。

```sh
python3 -B preflight.py --require excel
python3 -B testcase-generator/scripts/save_testcases.py examples/game/good --output-dir sample-output --name example
python3 -B unittest discover -s testcase-generator/tests
```

外部服务仅在用户指定时使用。飞书读写需宿主另具文档、表格或云盘能力及相应身份权限，未配置时仅本地交付并明确缺项。不得代改权限、线上配置或执行真实测试。内部评审不额外创建表格。
