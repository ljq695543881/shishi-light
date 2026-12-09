# 事事轻记 · Shishi Light

一个轻量的微信小程序任务整理工具，也是一条连接本机 AI 工具与任务清单的通道。

用户与 Codex、WorkBuddy 或其他支持 Skill/本地命令的 AI 工具完成工作后，AI 可以判断是否值得留存，并把未完成事项写入四象限、把已完成事项写入完成记录。

> 当前版本只面向**同一台电脑**：AI 工具、本机同步服务和微信开发者工具需要运行在同一设备上。不包含云同步，也不会让手机端与电脑端自动同步。

## 产品理念

事事轻记不追求复杂的项目管理，而是帮助用户打开小程序后立刻知道今天要做什么。

- 今日最重要的 3 件事
- 2×2 四象限任务视图
- 快速添加、编辑名称和移动象限
- 近三天完成记录
- 恢复或删除已完成事项
- AI 对话结束后的本机自动归档

## 工作方式

```mermaid
flowchart LR
    A["AI 工具中的工作对话"] --> B["shishi-task-sync 判断是否值得记录"]
    B --> C["本机 Python 投递脚本"]
    C --> D["127.0.0.1 AI 收件箱"]
    D --> E["微信开发者工具中的事事轻记"]
    E --> F["四象限待办 / 完成记录"]
```

本机服务只监听 `127.0.0.1`，首次运行时自动生成本机令牌。任务接口需要令牌，且不会开放浏览器 CORS 权限。

## 目录结构

```text
shishi-light/
├── miniprogram/                 # 微信小程序源码
└── skill/
    └── shishi-task-sync/        # 可复制使用的通用 Skill
        ├── SKILL.md
        ├── agents/openai.yaml
        └── scripts/
```

## 快速开始

### 1. 下载项目

```sh
git clone https://github.com/ljq695543881/shishi-light.git
cd shishi-light
```

### 2. 打开小程序

1. 安装并打开微信开发者工具。
2. 导入仓库里的 `miniprogram` 文件夹。
3. 使用测试号，或在 `miniprogram/project.config.json` 中换成自己的小程序 AppID。
4. 打开首页并保持微信开发者工具运行。

本机 AI 同步仅在微信开发者工具环境启用，正式手机端不会请求电脑的 `127.0.0.1`。

### 3. 安装 Skill

Codex：

```sh
mkdir -p ~/.codex/skills
cp -R skill/shishi-task-sync ~/.codex/skills/
```

WorkBuddy：

```sh
mkdir -p ~/.workbuddy/skills
cp -R skill/shishi-task-sync ~/.workbuddy/skills/
```

其他 AI 工具：

- 支持 `SKILL.md` 时，导入整个 `skill/shishi-task-sync` 文件夹。
- 不支持 Skill 时，可以把 `scripts/send_to_shishi.py` 配置成自定义本地命令。
- AI 工具必须能执行本机 Python 3 命令，纯网页聊天无法直接写入本机小程序。

安装后建议重新打开 AI 工具，让它重新发现 Skill。

### 4. 验证通道

```sh
python3 skill/shishi-task-sync/scripts/send_to_shishi.py "整理本周复盘" --quad q2
```

发送脚本会按需自动启动本机服务。小程序首页可见时会立即拉取，之后每 30 秒轮询一次。

投递完成事项：

```sh
python3 skill/shishi-task-sync/scripts/send_to_shishi.py "需求评审" --quad q1 --done
```

更新已有事项时，复用原任务 ID：

```sh
python3 skill/shishi-task-sync/scripts/send_to_shishi.py "需求评审" --quad q1 --done --id ai_xxx
```

只读查看微信开发者工具里的现有任务：

```sh
python3 skill/shishi-task-sync/scripts/read_miniapp_storage.py
```

## 四象限参数

| 参数 | 含义 | 示例 |
|---|---|---|
| `q1` | 重要且紧急 | 今天必须交付、线上故障 |
| `q2` | 重要不紧急 | 项目规划、提前准备、能力建设 |
| `q3` | 不重要但紧急 | 可委托的临时事务 |
| `q4` | 不重要且不紧急 | 低优先、可延后事项 |

## 数据与隐私

- 小程序任务保存在微信开发者工具本地存储中。
- AI 收件箱保存在当前用户目录的 `.shishi-light` 文件夹中。
- 仓库不包含用户任务、AppID、访问令牌或个人绝对路径。
- Skill 明确禁止记录密码、密钥、客户隐私和敏感人事信息。

## 当前限制

- 只支持同设备、本机环境。
- 不提供微信账号云同步。
- 不保证所有 AI 产品都能自动识别 `SKILL.md`；不支持时需要配置本地命令。
- Windows 可以使用 `py -3` 代替 `python3`；只读存储脚本找不到微信开发者工具目录时，可通过 `--root` 指定。

## License

[MIT](LICENSE)