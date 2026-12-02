# 脚本用法与环境

需要 Python 3.9+；核心脚本仅依赖标准库，不需要 API Key、Word 或联网。PDF 为可选功能，需要 PyMuPDF；扫描 PDF 仍需另行 OCR。不要擅自安装依赖。

以下命令从技能根目录执行；`python` 按实际环境改成 `python3` 或 `py -3`。从其他目录执行时使用脚本绝对路径，路径有空格时加引号。输出文件可放到任意有写权限的任务目录，不应污染安装目录。

## 常用命令

```bash
python scripts/build_whitelist.py --input original.docx --out checks/whitelist.md
python scripts/ai_scan.py --input original.txt --json checks/style-scan.json
python scripts/build_queries.py --input original.txt --out checks/queries.md --json checks/queries.json
python scripts/rewrite_plan.py --original original.txt --scan checks/style-scan.json --out checks/plan.md
python scripts/reduction_check.py --original original.txt --revised revised.txt --mode ai --json checks/fidelity.json
python scripts/consistency_check.py --original original.txt --revised revised.txt --whitelist checks/whitelist.md --json checks/consistency.json
python scripts/make_report.py --original original.txt --revised revised.txt --out checks/comparison.html
python scripts/final_report.py --original original.txt --revised revised.txt --mode ai --consistency checks/consistency.json --out checks/report.html --json checks/report.json
```

最后一个命令未提供人工逐句复核记录，会生成 `INCOMPLETE` 报告并退出 3，属于真实的未完成状态，不是程序崩溃。完成实际复核后才可加入 `--review checks/review.json`；记录格式见 [validation.md](validation.md)。不要复制一个 PASS 模板假装已经检查。

### 外部命中与策略标注

`rewrite_plan.py --hits matches.tsv` 每行：`原文完整句或句内连续片段<TAB>来源`。跨句命中需按句拆行，脚本会明确拒绝无法映射到单句的片段。来源只作外部记录展示，不能凭 TSV 本身证明来源已核验。`--scan` 的 JSON 必须来自当前原文。

`make_report.py --pairs pairs.tsv` 每行：`原文连续片段<TAB>改稿连续片段<TAB>策略说明`。不提供时按段落顺序对齐，拆并段落需人工核对。

### 风格画像

```bash
python scripts/learn_style.py learn --inputs author1.txt author2.docx --out checks/profile.json
python scripts/learn_style.py check --profile checks/profile.json --input revised.txt --json checks/style.json
```

只有实际执行后才向总报告提供 `--style-check checks/style.json`。`--require-style` 表示该任务将风格检查也列为验收条件；否则未执行项只是未执行。风格 WARN 需结合样本量判断，不为变成 PASS 而破坏内容。

### 可选计数

总报告支持 `--plan-total N --plan-done M`；提供后必须完成才达到约定检查完成状态。

`--queries-before N --queries-after M` 是执行者提供的计数，不自动检索，不验证检索来源。只有按相同原文片段配对且搜索条件可比时才报告比例；否则不要传这两个参数。可选 `--min-query-drop 0.6` 仅在用户确实约定此阈值时使用；本技能没有默认 60% 指标。基线为 0 时下降率不可计算，不能写成下降 100%。

旧参数 `--style-result PASS` 仅展示为未经验证的文字断言，不构成通过证据。旧版 `reduction_check.py` 恒为 0 的行为已更改，流水线应读取退出码和 JSON。

## 退出码

| 入口 | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| reduction_check | 已实现规则未发现差异 | 检测到保真差异 | 输入/运行错误 | — |
| consistency_check | 已实现规则未发现差异 | 存在需复核项 | 输入/运行错误 | — |
| learn_style check | 统计未提示偏差 | WARN，含小样本提示 | 输入/运行错误 | — |
| final_report | 已完成约定检查（含人工记录） | 某必需项 FAIL | 无效输入或证据 | 尚有必需检查缺失/WARN |
| 其他入口 | 成功生成产物 | — | 输入/运行错误 | — |

## 输入格式与提取边界

9 个入口共用读取器：UTF-8 TXT/MD/TEX、DOCX 主文档文字（含表格）、可选 PDF 文字层。`.json`、`.tsv` 参数由相应入口单独读取。

- DOCX 不包括页眉页脚、脚注、批注、文本框全部情况或嵌入对象；OMML 公式和图像中的文字不属于该提取器的保真范围。
- PDF 阅读顺序和表格可能失真，扫描 PDF 可能无文字层；此时需停止依赖自动结果，改用可靠文本并对照原件复核。
- TEX 作为原始文本检查，不执行宏、不展开 `\\input`、不编译公式。支持部分 `\\cite...{}` 标记，不是完整 LaTeX 解析器。
- 严格 UTF-8 读取，编码错误不会静默替换为乱码。
- 生成脚本不会创建或回写 DOCX/PDF；如要保持版式的 Word 成品，应使用宿主具备的文档工具并另行校验。
