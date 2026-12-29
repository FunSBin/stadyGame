# 协作守则（Codex / Antigravity 必读）

项目是给 3–4 岁、不识字的孩子玩的局域网网页游戏。完整规范见 [SPEC.md](SPEC.md)，有冲突时以 SPEC.md 为准。开工前先读 SPEC.md 和本次任务单（`docs/tasks/`）。

## 谁能改什么

| 角色 | 可以写 | 不可以写 |
| :-- | :-- | :-- |
| Claude（总指挥） | `SPEC.md`、`CLAUDE.md`、`AGENTS.md`、`docs/`、`.gitignore`、`web/data/data.json` | 原则上不写超过 50 行的业务代码 |
| Antigravity（`agy`） | `web/` 下的 `.html`、`.css`、`.js`、`manifest.json`、`img/` | `web/data/`、`web/audio/`、`scripts/`、根目录文件 |
| Codex（`codex`） | `scripts/`、`Dockerfile`、`docker-compose.yml` | `web/`（只读），发现问题只报行号和修改建议 |

唯一例外：`scripts/gen_tts_audio.py` 运行时可以写 `web/audio/`。

## 所有人都要遵守

1. 只改任务单点名的文件，不新建规范以外的目录。需要改别人的文件时，写进回复里，由 Claude 转派。
2. 不执行 `git commit`、`git push`、`git reset`、`git checkout` 等改动版本库的命令，提交由 Claude 负责。
3. 网页只用原生 HTML、CSS、JS，不用外网 CDN，不加构建工具，不用需要 HTTPS 的浏览器能力。
4. 不出现扣血、失败、Game Over、警报音；界面不依赖文字。
5. 汉字、拼音、数字和语音都从 `web/data/data.json` 读取，不写死在代码里。
6. 所有文件用 UTF-8（无 BOM）。Python 一律用 `scripts/.venv/Scripts/python.exe`。
7. 结束时如实说明：改了哪些文件、跑了什么验证、哪些没做或没验证。
