# X 自动发布

GitHub Actions 每五分钟检查一次。Buffer 确认发送后，程序随机等待 55–65 分钟。GitHub 调度延迟或 Buffer 排队可能延长实际间隔。

## 日常运行

- `config.json` 控制发布开关、Buffer 频道、粉丝目标、发帖间隔和每月上限。将 `posting_enabled` 设为 `false` 可停止新帖提交。
- `content/captions.json` 每行依次保存类型、标题、正文和结尾。默认按目标、励志、互动轮换。目标数字取自 `goal`，表示期望值。每类文案用完后使用内置短句组合。
- `mixed.py` 和 `styles.py` 用 Pillow 即时绘制八种海报。`style_offset` 调整轮换起点，默认值为 0。图片不会与最近九条成功帖子或待处理帖子重复。
- 如需使用自备素材，可另行提供 `content/posts.txt` 并将 `mixed` 设为 `false`。用两个空行或单独一行 `---` 分隔帖子。可选配图放在 `content/images/`，支持 JPG 和 PNG，每张不超过 5 MB。

## 发布安全

只在 GitHub Actions Secrets 设置 `BUFFER_API_KEY`。不要把密钥提交到公开仓库。工作流需要写入权限以保存 `state.json`。

保留 `state.json` 中的发送记录、文案摘要和图片摘要，历史配图无需常驻仓库。配额接近保留线时程序会暂停。提交结果不确定时，先核对 Buffer 与 Actions 日志，避免重复发送。

## 本地验证

使用与工作流相同的 Python、Pillow 和 DejaVu 字体环境。运行 `python -m unittest` 检查文案、配图、重试及计时逻辑，不会发帖。
