# X 自动发布

本项目使用公开 GitHub 仓库保存帖子和图片，通过 GitHub Actions 与 Buffer Free 自动发布到 X。标准 GitHub-hosted runner 在公开仓库免费。仓库中的帖子、图片、发布状态和代码都是公开的；不要把凭据提交到 Git。

## 你需要做的事

1. 在 GitHub 仓库 Settings → Secrets and variables → Actions → Secrets 中添加 `BUFFER_API_KEY`。
2. 确认 Buffer API key 对应的账号已连接目标 X 频道。`config.json` 中的 `channel_id` 已设置；`organization_id` 留空时会在首次发布时发现并保存到 `state.json`。
3. 工作流已在 YAML 中限制为仅申请 `contents: write`，用来保存 `state.json`；无需修改仓库全局默认权限。
4. 默认 mixed=true 按目标、励志、互动轮换。goal=3000 表示目标，按需修改。设 mixed=false 可回到素材池模式。素材池模式下，把帖子更新到 `content/posts.txt`，把 JPG 或 PNG 图片更新到 `content/images/`，再推送到默认分支 `main`。

配置默认允许自动发布。工作流每五分钟检查一次，成功发布后随机等待 70–90 分钟。GitHub 调度可能延迟，因此实际发帖间隔可能更长。你无需逐篇手动触发。

## 帖子和图片

系统随机选一条未发布帖子，并随机附一张图片。每张图片不能用于最近 9 条成功帖子；建议准备至少 10 张不同图片。图片需为 JPG 或 PNG，且单张小于 5 MB。帖子最长 280 个字符。

将所有帖子放在 `content/posts.txt`。连续两个空行或单独一行 `---` 分隔帖子；帖子内部可以换行或留一个空行。系统不会重复发布已记录的文字。暂时没有未发布文字或可用图片时会暂停，推送新内容或图片后自动恢复。

## 配额和安全记录

Buffer Free 每个频道每 30 天提供 1,000 次 GraphQL API 请求。发布器复用 Buffer 响应里的额度信息、减少重复查询，并保留 15 分钟、24 小时和 30 天配额余量。额度接近保留线时会暂停，等额度窗口恢复后自动继续。外部 API 使用或需要额外状态核对时，可能更早暂停。

`state.json` 保存内容预留、提交、排队、成功和暂停状态。每次创建帖子前，工作流先把不确定提交状态推送到 GitHub。调用结果不确定时不会自动重发；需要在 Buffer 中确认后再人工修复状态。仅 Buffer 返回 `sent` 且有 `sentAt` 的帖子计入 UTC 月度成功数。每月上限为 1,000 条。

如果工作流因状态不确定、密钥缺失或其他错误暂停，请先检查 GitHub Actions 日志和 Buffer。修复后再按状态记录处理；不要清空 `state.json`。
