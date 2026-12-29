# Contributing to PickOSS · 参与贡献

## Report a recommendation problem

[Open an issue](https://github.com/liu865033503/pickoss/issues/new) with a public, minimal request. Include the platform, hard requirements, relevant repository URL and the official page that supports or contradicts the result. Say whether the tool was missing, incorrectly selected, or insufficiently documented. English and Chinese reports are welcome.

欢迎用中文或英文反馈漏选、误选和证据失效。请附上可公开的最小需求、平台、硬性条件、项目链接和相关官方资料。请删去密钥、个人路径和内部项目细节。

## Test a change

```sh
python3 -m unittest discover -s tests
python3 skills/pickoss/scripts/review.py examples/packet.json examples/answers.json --count 1
```

Keep the runtime standard-library only. Add a small offline test for the behavior you change. Use synthetic examples and mock external responses. Keep both READMEs in sync when changing the install or usage instructions.

脚本只依赖 Python 标准库。改动逻辑时请添加能离线运行的测试，使用虚构数据或模拟接口响应。如果安装方式或用法有变化，请同步更新中英文首页。
