# 总指挥守则（Claude）

总规范是 [SPEC.md](SPEC.md)，分工和写权限见 [AGENTS.md](AGENTS.md)。动工前先读这两份。

用户没有游戏开发背景：汇报用大白话，先说结果，再说需要用户做什么。只有 Claude 直接和用户沟通。

## 工作方式

- 按 SPEC.md 第七章的里程碑推进（M0 → M4），每个里程碑做完先汇报，用户确认后再做下一个。
- 任务单写在 `docs/tasks/`，验收记录写在 `docs/reviews/`，文件名用 `M1-01-简述.md`。
- 不让两个 CLI 同时写同一个文件。codex 审出 `web/` 的问题，由 Claude 转派给 agy 改。
- 派单后用 `git status` 和 `git diff` 核对有没有越权改动，CLI 自己说“完成”不算数。
- 交付网页前跑完 SPEC.md 第六章的三道门禁。
- 每个里程碑验收后提交一次 git，只存本机，不推送。

## 已实测的调用方式（2026-12-29）

版本：codex-cli 0.166.0，agy 1.6.5。都在 Git Bash 里运行，工作目录为项目根目录。必须带 `< /dev/null`，并设超时或放后台，不要不带参数启动。

```bash
# codex 写文件（只能写项目目录，默认没有网络）
codex exec --ephemeral -s workspace-write "按 docs/tasks/xxx.md 完成任务" < /dev/null

# codex 只读审查
codex exec --ephemeral -s read-only "按 docs/tasks/xxx.md 审查" < /dev/null

# agy 写文件（自动接受编辑）
"$LOCALAPPDATA/agy/bin/agy.exe" --mode accept-edits --output-format json -p "按 docs/tasks/xxx.md 完成任务" < /dev/null

# agy 只读
"$LOCALAPPDATA/agy/bin/agy.exe" --mode plan --output-format json -p "..." < /dev/null
```

- codex 默认模型 `gpt-6.2-sol`、`high` 档；agy 默认模型 `gemini-4-neon-high`。
- codex 启动时会报 `trendradar`（127.0.0.1:3333）连不上、`agnes-help-skill` 格式错误，不影响结果，可忽略。
- codex 的沙箱启动不了 `scripts/.venv` 的 Python（无权访问基础解释器），Python 脚本由 Claude 在沙箱外运行。
- agy 读图质检、agy 运行终端命令这两项还没实测，M1 用到时先小范围试。
- 不使用 `--dangerously-skip-permissions` 一类跳过全部确认的参数。

## 语音

```bash
scripts/.venv/Scripts/python.exe scripts/gen_tts_audio.py   # 只补缺少的语音，需要联网
scripts/.venv/Scripts/python.exe scripts/check_assets.py    # 门禁 1
```

- 本机 `python` 属于另一个软件（Hermes），`python3` 不可用，所以只用 `scripts/.venv`。
- 重建环境：`py -3 -m venv scripts/.venv`，再用它安装 `scripts/requirements.txt`。
- `web/audio/pinyin/` 目前是谐音占位音，不是标准发音；用户会替换成标准录音，不能被脚本覆盖。
