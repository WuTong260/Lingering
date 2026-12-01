# 00 · 实验脚手架

在被告知“可以持续创作直到已用额度达到 95%”之后，Codex 首先自己搭建了两个工程辅助工具，一个用来监控自身额度，另一个用来验收自己手写的二进制图像编码。

---

## 0.1 额度监测脚本 · `quota.py`

* **文件**：[`quota.py`](./quota.py)
* **作用**：扫描本机 `~/.codex/sessions/` 下最新修改的 `rollout-*.jsonl` 会话日志，提取最后一条包含 `rate_limits` 的 `token_count` 记录，输出各个时间窗口的 `used_percent`。
* **背景**：在整个创作期间，Codex 每完成一个子项目就会运行一次 `quota.py`，确认已用额度仍低于 95% 后再决定开启下一个方向，直到阈值触发才停笔。

## 0.2 原生 GIF 解码校验器 · `validate-film.swift`

* **文件**：[`validate-film.swift`](./validate-film.swift)
* **作用**：在《返潮》系列中，Codex 没有使用任何图像处理库，而是纯手写了 GIF89a 文件头与 LZW 压缩算法来生成 `undertow.gif`。为了确保手写的字节流没有细微的比特错位，它专门写了这段 Swift 代码并编译运行，调用 macOS 原生的 `ImageIO` / `CoreGraphics` 框架逐帧解码校验。
