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

> 当前 AI 通道只用于**同设备场景**：AI 工具和事事轻记小程序需要在同一台电脑上使用。首次在小程序中点击“连接 AI”后，Skill 会自动定位当前账号的本地任务数据，之后优先直接写入；暂时无法定位时才使用本机收件箱兜底。它不是微信账号云同步，也不能让手机直接访问电脑上的任务。

## 快速安装

### 方法一：把这段话发给 AI

这是最简单的安装方式。复制下面整段内容，发给支持读取文件和运行本机命令的 AI 工具：

```text
请帮我安装并配置这个 Skill：
https://github.com/ljq695543881/shishi-light

要求：
1. 将仓库中的 shishi-task-sync 目录安装到当前 AI 工具的 Skill 目录；
2. 完整阅读 shishi-task-sync/SKILL.md，并按其中规则决定何时记录任务；
3. 检查本机可以运行 Python 3；
4. 安装后只运行脚本的 --help 做检查，不要创建测试任务；
5. 告诉我安装位置、检查结果，以及下一步如何在事事轻记中完成本机连接。
```

### 方法二：手动安装

先下载仓库：

```sh
git clone https://github.com/ljq695543881/shishi-light.git
cd shishi-light
```

根据 AI 工具选择安装位置：

| AI 工具 | 安装方式 |
|---|---|
| Codex | `cp -R shishi-task-sync ~/.codex/skills/` |
| WorkBuddy | `cp -R shishi-task-sync ~/.workbuddy/skills/` |
| 其他支持 `SKILL.md` 的工具 | 导入整个 `shishi-task-sync` 文件夹 |
| 不支持 Skill、但能执行本机命令的工具 | 将 `scripts/send_to_shishi.py` 配置为本地命令 |

安装后重新打开 AI 工具，让它重新发现 Skill。

安装 Skill 和投递任务都不要求小程序一直运行。首次使用时，在小程序首页右上角点击“连接 AI”，再点击“复制安装指令”，把整段内容粘贴给同一个 AI 工具。复制的内容会同时包含仓库地址、当前电脑的绑定码和使用规则，AI 工具不需要用户手动拼接参数。之后 Skill 会自动识别绑定账号并直接写入本地数据；没有完成绑定时，任务会先保存到本机收件箱，但要在已发布小程序中直接看到任务，必须先完成本机绑定。

### 使用前提

1. 电脑已安装 Python 3。
2. 首次使用需要在同一台电脑上打开「事事轻记」小程序，并点击首页右上角的“连接 AI”。
3. AI 工具可以读取本地 Skill，并执行本机 Python 命令。

纯网页聊天、无法运行本机命令的 AI 产品，不能直接使用这条本地通道。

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

Skill 会读取本机已经保存的任务，以及还没来得及进入小程序的本机收件箱任务，找出本周标记为已完成的事项，再用自然语言帮你总结。查询时不需要打开小程序，也不需要云服务。

目前支持的时间范围包括：

- 今天完成了什么
- 昨天完成了什么
- 这周完成了什么
- 最近 7 天完成了什么

## 工作原理

```mermaid
flowchart LR
    A["AI 工作对话"] --> B["Skill 判断是否值得记录"]
    B --> C["本机 Python 投递脚本"]
    C --> D["绑定码定位本地数据"]
    D --> E["事事轻记本地任务存储"]
    C -. 找不到绑定 .-> F["本机收件箱兜底"]
    E --> G["四象限待办 / 完成记录"]
    F -. 查询时合并 .-> G
```

- 绑定成功后，Skill 会扫描本机候选数据文件，寻找小程序生成的唯一绑定标记。
- 写入本地任务数据前会校验格式，并在 `.shishi-light/backups` 中保留备份。
- 数据不上传云端；绑定码只用于定位当前账号，不包含任务内容或电脑路径。
- 没有完成绑定或暂时无法读取本地数据时，脚本自动退回仅监听 `127.0.0.1:17890` 的本机收件箱服务。
- 直接写入成功后，重新进入小程序即可查看最新结果；兜底收件箱主要用于保留任务和供 Skill 查询。
- AI 查询时会合并小程序记录和未接收收件箱，避免遗漏刚完成但尚未展示的事项。
- 脚本只使用 Python 3 标准库，不绑定 Codex、WorkBuddy 或其他特定 AI 产品。

## 手动测试

完成本机连接后，执行命令即可写入本地任务；如果小程序已经打开，重新进入页面查看结果：

```sh
python3 shishi-task-sync/scripts/send_to_shishi.py "整理本周复盘" --quad q2
```

投递已完成事项：

```sh
python3 shishi-task-sync/scripts/send_to_shishi.py "需求评审" --quad q1 --done
```

如果同一台电脑绑定了多个账号，可以指定小程序显示的绑定码：

```sh
python3 shishi-task-sync/scripts/send_to_shishi.py "需求评审" --quad q1 --done --binding-code SHI-ABCD-EFGH-JKLM
```

读取已绑定的小程序本地任务，用于去重或更新状态：

```sh
python3 shishi-task-sync/scripts/read_miniapp_storage.py
```

Windows 上如果没有 `python3` 命令，请使用 `py -3`。

### 四象限参数

| 参数 | 含义 | 典型情况 |
|---|---|---|
| `q1` | 重要且紧急 | 今天必须交付、线上故障、阻塞他人 |
| `q2` | 重要不紧急 | 项目规划、提前准备、能力建设 |
| `q3` | 不重要但紧急 | 可委托的临时事务、低价值催办 |
| `q4` | 不重要且不紧急 | 低优先、可延后；无法判断时使用 |

## 仓库结构

```text
shishi-light/
├── README.md
├── assets/
│   ├── shishi-home.png
│   └── shishi-quadrants.png
└── shishi-task-sync/
    ├── SKILL.md
    ├── agents/
    │   └── openai.yaml
    └── scripts/
        ├── ai_sync_server.py
        ├── query_shishi_tasks.py
        ├── read_miniapp_storage.py
        ├── storage_bridge.py
        └── send_to_shishi.py
```

AI 应优先完整阅读 `shishi-task-sync/SKILL.md`。README 面向安装者，SKILL.md 才是判断、投递、去重和执行纪律的规范来源。

## 数据与隐私

- 不依赖云开发，不把任务上传到第三方服务器。
- 本机服务不监听局域网或公网地址。
- 本地写入前自动备份任务数据；绑定码只用于定位当前账号。
- 仓库不包含小程序源码、用户任务、AppID、访问令牌或个人绝对路径。
- Skill 明确禁止记录密码、密钥、客户隐私和敏感人事信息。

## 常见问题

### 支持哪些 AI 工具？

不限定品牌。只要工具能读取 `SKILL.md`、访问本地文件并执行 Python 3 命令，就可以接入。不同工具的 Skill 目录和自动触发能力可能不同。

### 为什么命令返回成功，小程序里还没看到？

`"queued": true` 表示任务已经进入小程序本地数据，或已经进入本机收件箱。若返回 `delivery: "local-inbox"`，说明本次没有完成绑定定位；Skill 仍可查询收件箱内容，但要在已发布小程序中看到任务，请先在小程序中点击“连接 AI”，并确认后续投递返回 `delivery: "local-storage"`。

### 手机端能同步吗？

不能。手机无法访问电脑上的本地任务数据。这个版本只解决同一台电脑上 AI 工具与事事轻记小程序之间的本地连接。

### 会把每次对话都记下来吗？

不会。Skill 只记录明确、可执行或可验证的事项；拿不准时不记录，并且每轮最多记录 3 条。

### 可以更新已有任务，而不是重复创建吗？

可以。Skill 会先读取现有任务做去重；标记既有任务完成时，会尽量复用原任务 ID。
