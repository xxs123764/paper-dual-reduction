# 可选作者文风参考

仅使用用户提供或明确指定的作者本人样文。按语言分别建画像；领域与体裁差异大的材料不要强行混合。画像是描述统计，不是作者身份认证。

```bash
python scripts/learn_style.py learn --inputs author1.txt author2.docx --out checks/author-profile.json --name author
python scripts/learn_style.py check --profile checks/author-profile.json --input revised.txt --json checks/style.json
```

- 从句长、段落、连接词、被动语态、标点等观察偏好。英语高频短语取真实连续词组，不删除中间词拼造“口头禅”；中文不生成不可靠的短语画像。
- 单篇或少于 3000 词/汉字的样本标为低置信度，短改稿同样只作参考。WARN 不代表改稿质量差。
- 不为统计相似强制重复词组、改变小数密度、弱化结论、增加第一人称或把“可能”改为确定判断。
- 同一个作者可有多种文风。体裁、章节和编辑要求应优先于机械分布。
- 画像由本地脚本生成，默认不记原始文件名，只记录样本数量和摘要。文本和画像都留在任务输出目录；不要写入技能目录或发布到仓库。
- 旧版画像有不同统计口径，需重新 learn，不直接拿旧画像判定 PASS。

没做风格学习时如实注明未执行；用户没有要求时无需为此阻塞改稿。
