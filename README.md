# Paper Dual Reduction

**通用论文表达改写 Skill｜中英文｜本地辅助检查｜MIT**

面向作者本人的论文：减少模板化表达，在保留引用的前提下重新组织重复表述，并比较原稿与改稿中的关键文本信息。采用标准 `SKILL.md` 目录结构，可放入支持 Agent Skills 的助手，也可让其他助手显式读取后使用。

**这不是 AI 鉴定器或论文数据库查重系统，不保证任何官方检测分数。** 实际改写由你使用的 AI 助手或人工完成；Python 脚本负责候选提示、规则比对和报告。

## 下载后怎么用

### 方式一：作为 Skill 安装

下载 ZIP 并解压，将完整的 `paper-dual-reduction` 目录放进所用助手的技能目录。正确层级是 `技能目录/paper-dual-reduction/SKILL.md`，不要多套一层仓库目录。

安装路径以宿主官方文档为准。例如 Claude Code 支持项目 `.claude/skills/`，Codex 支持项目 `.agents/skills/`。这只是不同的发现入口，核心文件和脚本相同；部分宿主需要重新加载会话。

安装后可以说：

> 使用 paper-dual-reduction 优化这个段落的论文表达。保留数字、单位、公式、引用和结论，直接给改稿。

> 只诊断这篇论文的模板化表达，先不改文件。

> 根据我提供的查重报告，改写标记片段，保留出处。输出改稿和对照，注明尚未完成的检查。

### 方式二：让其他助手显式读取

把目录交给可读文件的助手，说明：

> 请读取 paper-dual-reduction/SKILL.md，并按其中与本任务相关的流程处理我的论文。需要的 references 按需读取。原文路径是……，本次只改……，输出到……。

如果助手只能聊天，可提供 `SKILL.md` 和相关参考文档的内容并粘贴待改段落。没有脚本执行能力时只做改写与人工核对，不能声称机器检查已运行。

**“通用”指核心说明与 Python 脚本不依赖特定应用；不意味着所有应用都支持自动发现、执行脚本或生成 Word 文件。**

## 环境与输入

- Python 3.9+，Windows / macOS / Linux。
- 核心功能仅使用标准库，不需要 API Key、不调用外部服务。
- 输入：UTF-8 TXT、MD、TEX、DOCX 主文档文字；PDF 文字层需要可选依赖 PyMuPDF。
- DOCX 公式对象、脚注、页眉页脚及 PDF 版面仍需对照原件核对。扫描 PDF 需要另行 OCR。
- 脚本输出 TXT/Markdown/JSON/HTML；不自动回写 Word 排版。

## 先运行一个例子

在解压目录打开终端。`python` 是 Python 3 解释器的占位写法；若你的命令是 `python3` 或 `py -3`，请相应替换。

```bash
python scripts/reduction_check.py --original examples/original.txt --revised examples/revised.txt --mode ai --json checks/fidelity.json
python scripts/consistency_check.py --original examples/original.txt --revised examples/revised.txt --whitelist examples/whitelist.md --json checks/consistency.json
python scripts/make_report.py --original examples/original.txt --revised examples/revised.txt --out checks/comparison.html
python scripts/final_report.py --original examples/original.txt --revised examples/revised.txt --mode ai --consistency checks/consistency.json --out checks/report.html --json checks/report.json
```

最后一步会生成 **INCOMPLETE** 报告并退出 **3**，因为还没有实际人工逐句复核记录。这是刻意设计的真实状态，不是运行失败。完成实际核对后再按 [复核记录格式](references/validation.md) 提供 `--review`，不要为了让报告变绿而照抄 PASS。

## 两种模式

| 模式 | 处理什么 | 不代表什么 |
|---|---|---|
| A · 表达自然度 | 重复开场、冗余过渡、过密句法、空泛措辞 | 不是判断“是否 AI 写作”或预测 AI 率 |
| B · 有出处的改述 | 用户指出的重复片段、合理的观点重组 | 不删除出处，不把他人成果变成作者贡献 |

短段落直接改写，全文任务按小批核对。没有检测报告也能优化表达。未要求的风格画像或外部检索不阻塞交付；没有运行的检查如实标为未执行。

## 脚本

| 脚本 | 用途 |
|---|---|
| `build_whitelist.py` | 生成保护术语候选，可人工增删 |
| `ai_scan.py` | 本地文风观察及带位置的候选句，不判断 AI 来源 |
| `build_queries.py` | 生成外部比对查询，不自动联网 |
| `rewrite_plan.py` | 从原文、扫描 JSON 或外部命中记录生成候选计划 |
| `reduction_check.py` | 比较数字、常见单位组合、引用及出现次数；描述词组重合 |
| `consistency_check.py` | 交叉引用标记增减、保护术语拼写、新缩写提示 |
| `learn_style.py` | 可选作者风格画像及对比 |
| `make_report.py` | 保留空格、中文逐字高亮的原改 HTML 对照 |
| `final_report.py` | 汇总真实检查状态，并拒绝沿用不同版本稿件的记录 |

完整参数见 `python scripts/脚本名.py --help` 及 [命令说明](references/commands.md)。所有脚本共享 `scripts/common.py`，复制时不要漏掉。

## 结果怎么看

- **PASS**：该项已实现的规则没有发现问题，不是语义完全一致的证明。
- **WARN / FAIL**：需要定位复核；风格 WARN 可能只是样本小。
- **NOT_RUN / INCOMPLETE**：未运行或尚未完成，不冒充通过。
- 8-gram 保留率和改写比例是本地描述统计，不等于官方重复率，也没有“全文必须改够多少”的配额。
- 数字相同仍可能对应错对象；否定、限定范围、公式与引用归属必须逐句复核。

本地脚本不自动发送论文。联网搜索或使用外部检测服务需另行确认作者授权，并遵守所在单位的资料规则。搜索零命中不能证明没有文字重合。

## 测试与 GitHub 发布

```bash
python -m unittest discover -s tests -v
```

仓库附 GitHub Actions 工作流，配置了 Linux、Windows、macOS 的 Python 标准库测试。本次交付的实际运行环境与结果见 [验证记录](docs/VALIDATION.md)；配置 CI 不等于已经在三系统跑过。

发布时，把此目录**内的文件**上传到 GitHub 仓库根目录，确保根目录能看到 `README.md`、`SKILL.md`、`LICENSE`、`scripts/` 和 `.github/`。也可以把 ZIP 作为 Release 附件。GitHub 下载源码 ZIP 时通常带仓库外层目录，安装时仍按前述正确层级放置。

不要上传自己的论文、检测报告、作者画像或临时检查产物；`.gitignore` 已覆盖默认输出目录。提交问题时使用可公开的最小示例，描述输入、命令、预期与实际结果。

## 相对原包的主要改进

- 修复句级 6-gram 与全文 8-gram 混比导致“未改也算已改”的问题。
- 加入一位整数、精度、符号、次数、常见数值单位组合和新增内容检查。
- 报告区分规则结果、人工声明与未执行项，检查记录绑定当前提取文本。
- 修复英文空格、增删段落 HTML 列数、标点统计和脱离原文拼造风格短语的问题。
- 去掉固定全文改写额度、强行“人味”指标、虚构具体参数的改写示例与重复审批。
- 不附带个人画像；安装目录可只读，任务结果写入用户指定的输出目录。

## 许可证与格式依据

采用 [MIT License](LICENSE)：允许使用、修改、分发和商用，分发副本时保留版权与许可证说明；软件按原样提供。许可证适用于本工具与文档，不改变输入论文、文献及检测报告各自的权利。

目录格式依据 [Agent Skills 规范](https://agentskills.io/specification)。宿主安装方式参见 [Claude Code 官方文档](https://code.claude.com/docs/en/skills) 与 [Codex 技能文档](https://learn.chatgpt.com/docs/build-skills)。许可条件以 [MIT 正文](https://opensource.org/license/mit)为准。
