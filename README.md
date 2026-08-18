# reasonix-cards

Reasonix 可视化学习卡片插件 —— 用 MCP 工具在聊天里渲染 PNG 卡片。

Reasonix 桌面端通过 MCP 的 `image` content 把工具返回的图片内嵌渲染到对话。
`reasonix-cards` 暴露 `render_card` 工具，用 `matplotlib` 生成清晰的可视化学习卡片，
再以 image content 返回，无需额外客户端配置。

## 已支持主题

| topic | 内容 |
|---|---|
| `taylor-intro` | 泰勒级数入门：`sin(x)` 的 1/3/5/7 次麦克劳林多项式逼近对比图 + 展开公式 |

## 安装

### 方式一：全局 config.toml（本机直装）

在 Reasonix 全局 `config.toml`（Windows：`%AppData%\reasonix\config.toml`）追加：

```toml
[[plugins]]
name    = "reasonix-cards"
command = "<你的 python.exe 绝对路径>"
args    = ["<本仓库>/src/server.py"]
```

然后 `reasonix` 或桌面端 **重启 / 重连 MCP**，`render_card` 工具即上线。

> 依赖：`pip install pillow matplotlib`（卡片渲染用）。中文字体验证过 Microsoft YaHei / SimHei /
> Noto Sans SC。

### 方式二：作为插件包安装

本仓库含 `reasonix-plugin.json`，可通过插件包流程安装：

```bash
reasonix plugin install git:github.com/<owner>/reasonix-cards --dry-run
reasonix plugin install git:github.com/<owner>/reasonix-cards --yes
```

## 用法

Agent（Reasonix）调用：

```
render_card(topic="taylor-intro")
```

返回 2200×1600 PNG，桌面端直接内嵌在回复里。

## 自测

```bash
python scripts/test-client.py examples/taylor-intro.png
```

脚本会以一个独立的 MCP stdio 客户端完成 `initialize → tools/list → tools/call` 全链路，
并把生成的卡片存到 `examples/taylor-intro.png`。

## 结构

```
src/cards.py       卡片渲染（matplotlib + Pillow，当前为泰勒级数）
src/server.py      MCP stdio JSON-RPC server（零第三方依赖协议层）
scripts/test-client.py  自建 MCP 客户端测试
reasonix-plugin.json    插件包 manifest
```

## 许可

MIT
