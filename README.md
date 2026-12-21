<div align="center">

# 🪶 事事轻记 AI Task Sync

**让 AI 在工作结束后，自动把值得留下的事项送进「事事轻记」。**

待办进入四象限，完成事项进入完成记录；全程只在同一台电脑上运行。

![Skill](https://img.shields.io/badge/Type-AI%20Skill-07C160?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.x-3776AB?style=flat-square)
![Local](https://img.shields.io/badge/Data-Local%20Only-64748B?style=flat-square)

[快速安装](#快速安装) · [小程序介绍](#事事轻记是什么) · [工作原理](#工作原理) · [手动测试](#手动测试) · [常见问题](#常见问题)

</div>

## 小程序界面

<table width="100%">
  <tr>
    <td width="50%" align="center">
      <img src="assets/shishi-home.png" alt="事事轻记首页：今日最重要的3件事与快速添加任务" width="320">
    </td>
    <td width="50%" align="center">
      <img src="assets/shishi-quadrants.png" alt="事事轻记首页：2×2四象限与近三天完成记录" width="320">
    </td>
  </tr>
  <tr>
    <td align="center"><strong>今天做什么</strong><br>今日三件事与快速添加</td>
    <td align="center"><strong>事情放哪里</strong><br>四象限与完成记录</td>
  </tr>
</table>

> 截图使用演示任务生成，不包含真实用户数据。

## 它解决什么问题

在 Codex、WorkBuddy 或其他 AI 工具里做完一项工作后，真正值得留下的待办和成果，往往还要再手动整理一次。

`shishi-task-sync` 会在对话结束时判断：

- 需要继续推进的事项 → 写入「要做的事情」，并选择四象限。
- 已经完成的成果 → 写入「已完成的事情」。
- 纯问答、闲聊、临时分析和敏感信息 → 不记录。

用户不需要每次复制粘贴，也不会因为一句普通对话产生大量无效任务。

## 事事轻记是什么

「事事轻记」是一个轻量的微信小程序任务整理工具。它不追求复杂的项目管理，而是让用户打开后立刻知道今天要做什么。

- 今日最重要的 3 件事
- 2 × 2 四象限任务视图
- 快速添加、修改名称和移动象限
- 近三天完成记录
- 恢复或删除已完成事项
- 接收同一台电脑上 AI 工具整理出的任务

> v2.2 适用于同一台 Mac 上的微信和支持本地 Python 3 命令的 AI 工具。需要小程序包含「开启并复制指令」的文件同步功能。要显示工具名称和数量，还需要支持多工具登记的小程序版本。暂不支持手机或 Windows 同步。

## 快速安装

1. 在 Mac 微信打开「事事轻记」，点击「连接 AI → 开启并复制指令」，保持首页打开。
2. 把指令发给支持本地文件和命令的 AI 工具。它会从 [shishi-task-sync](./shishi-task-sync) 安装或更新 Skill，并用自己的产品名连接。部分工具需要重新打开会话才会加载 Skill。
3. 要再连接一个工具，点「复制连接指令」，把指令发给另一个 AI。多个工具共用同一份任务，已配对数量按工具名称去重，不代表实时在线数。旧版连接没有工具名称，请更新后分别重新连接一次。

手动安装时，将整个 `shishi-task-sync` 目录放入 Codex 的 `~/.codex/skills/` 或 WorkBuddy 的 `~/.workbuddy/skills/`。更新前先备份已有目录，避免覆盖自定义修改。

## 跨会话自动记录

每个工具各连接一次。只有收到本次配对回执后才启用保存的绑定。配置仅存放在本机 `~/.shishi-light/bindings/`，与 Skill 版本分开。未确认时保持首页打开，再执行 status，切勿反复投递。

在已安装的 shishi-task-sync 目录内执行以下命令。将 Codex 换成 WorkBuddy 即可为它单独设置。

```sh
python3 scripts/bridge.py status --client Codex
python3 scripts/auto_record.py enable --client Codex
```

- Codex 会更新 `~/.codex/AGENTS.md` 的专用段落。
- WorkBuddy 会更新 `~/.workbuddy/USER.md`。还需要把脚本输出的【事事轻记自动记录】段落追加到「设置 → 个性化 → 给 WorkBuddy 的指令」并保存。保留已有指令。仅修改本地偏好可能不会触发。
- 新开会话后，工具按规则判断是否记录。能否执行取决于客户端、模型、全局偏好和本地文件权限。没有后台监听。纯问答、敏感信息、示例和明确要求跳过的内容不记录。
- 关闭时将 enable 换成 disable。WorkBuddy 还需移除个性化指令中的那一段。要忘记默认绑定，可运行 `python3 scripts/bridge.py forget --client Codex`。这不删除小程序中的任务。
- 其他 AI 工具可显式提供 --client 并使用其全局偏好。首次配对使用 --binding-code，日常命令不需要重复提供。

## 怎么使用

安装并完成一次本机连接后，正常和 AI 工作即可，不需要记命令。

例如：

```text
用户：把首页四象限改成 2×2，并检查窄屏显示。
AI：完成修改和验证。
```

如果这项工作确实完成，Skill 会把“优化首页四象限布局”作为完成记录投递；如果还有后续事项，则会放入合适的四象限。同步是静默收尾动作，不会打断正常回答。

也可以明确告诉 AI：

```text
把“准备下周产品复盘”记到事事轻记，重要但不紧急。
```

### 查询完成记录

你也可以直接问 AI：

```text
我这周做了什么？
```

Skill 按最近一次同步的任务快照回答，支持今天、昨天、本周、最近 7 天。尚未收到小程序确认的投递不计入完成记录。

## 工作原理

Skill 按绑定码定位本机小程序的专用目录，写入独立消息。小程序首页在前台时约每 3 秒检查一次，保存成功后更新快照和回执。小程序关闭时任务会排队。无需后台 HTTP 服务或云数据库。

## 手动测试

进入已安装的 shishi-task-sync 目录，把 CODE 替换为本机绑定码，工具名改为自己的产品名。以下操作不会创建任务。

```sh
python3 scripts/bridge.py pair --binding-code CODE --client "Codex"
python3 scripts/bridge.py status --client Codex
```

## 常见问题

- **怎样确认收到了？** `acknowledged` 表示小程序已确认，`pending` 表示仍在排队。保持首页打开，用 status 加 `--receipt 文件名` 检查原回执，不要重复发送。最近 200 条成功回执可查询。
- **为什么找不到绑定？** 检查小程序版本、当前绑定码和本地文件权限。开发者工具、微信预览和正式版可能使用不同目录和绑定码。微信客户端改变文件路径后可能需要更新 Skill。
- **谁能访问数据？** 文件通道在本机保存明文任务。绑定码用于定位目录，工具名由工具自行提供。只向可信工具开放文件权限。脚本不上传数据，AI 产品本身如何处理读取的内容取决于其服务和设置。
- **怎样更新已有事项？** 先查询原任务，使用原 ID 和标题更新完成状态，避免重复创建。详见 [SKILL.md](shishi-task-sync/SKILL.md)。
