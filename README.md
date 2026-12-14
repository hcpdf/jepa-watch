# jepa-watch

监控浙江大学 JEPA 方向博士生 **Junhan Sun**（X [@DavidSunok47](https://x.com/DavidSunok47) / GitHub [DavidSunok](https://github.com/DavidSunok) / HuggingFace `DavidSunok`）是否已交付他 2026-12-13 承诺的「彻底解决 JEPA 并开源」。

跑在 GitHub 的服务器上，**本机开不开机都一样的**。

## 它会推什么

| 级别 | 触发条件 | 是否推送 |
|---|---|---|
| 一级 | GitHub 出现新仓库 | ✅ |
| 一级 | 任一仓库 `pushed_at` 晚于基线（有新代码） | ✅ |
| 一级 | HuggingFace 出现新模型 / 新数据集 | ✅ |
| 一级 | arXiv 出现他署名的新论文 | ✅ |
| — | 点 star、提 issue、别人转发 | ❌ 静默 |
| — | 一切正常、没变化 | ❌ 静默，不打扰 |

> `pushed_at` 而不是 `updated_at`。`updated_at` 会被人点 star 触发，`pushed_at` 才代表代码真的变了。

## 部署步骤

### 1. 建仓库

打开 https://github.com/new

- Repository name：`jepa-watch`
- 选 **Public**（公开仓库 Actions 分钟数**无限免费**；私有仓库每月 2000 分钟，每 15 分钟一次会超）
- **不要**勾 "Add a README file"

### 2. 上传文件

在新仓库页面点 **uploading an existing file**，把本目录下的 `.github/` 和 `watch/` 两个文件夹整个拖进去，Commit。

`.github` 是隐藏目录，Windows 资源管理器里需要先打开「显示隐藏的项目」才能看到。

### 3. 配 Secret

仓库 → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**

- Name：`DINGTALK_TOKEN`
- Secret：钉钉机器人 webhook 里 `access_token=` 后面那一串

token 只存在 GitHub 的加密存储里，不会出现在仓库文件或日志中。

### 4. 手动跑一次验证

仓库 → **Actions** 标签 → 左侧选 **JEPA watch** → 右侧 **Run workflow** → 绿色按钮。

等 30 秒左右刷新，点进这次运行看日志，正常应该长这样：

```
[github] 检查 11 个仓库，最新 push: 2026-12-04T06:01:20Z
[hf/models] 当前 1 条
[arxiv] 查询 au:"Junhan Sun" 命中 10 条
[result] 无新进展
```

看到「无新进展」就说明基线对上了，没有误报。之后再出现变化才会推钉钉。

## 日常维护

- **不需要你管**。每 15 分钟自动跑，有变化才推。
- **仓库 60 天没活动，GitHub 会自动停用定时任务**。`keepalive.yml` 每月提交两次心跳，专门防这个，不用手动干预。
- **改基线**：如果某次推送是误报，把 `watch/state.json` 里对应仓库的 `pushed_at` 改成新值即可。
- **手动自检**：`DINGTALK_TOKEN=xxx python3 watch/selftest.py`，会打印 arXiv 最新命中并推一条测试消息。

## 它做不到什么

只判断「**有没有**新东西」，不做「**这是不是真突破**」的技术判断。收到通知后回 WorkBuddy 问一句，让它看论文/代码内容给结论。
