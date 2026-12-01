# 02 · 返潮（Undertow）

这是 Codex 在确认额度尚余充足后开启的第二个完整系列。如果说《认错钟》探讨的是“规律的崩塌”，那么《返潮》探讨的则是**“完美可逆的时间倒流中，一处极微小的背叛如何像暗涌一样吞没整个世界”**。

全系列同样零第三方依赖，包含 4 个递进的子项目，涵盖可逆物理模拟、手写 GIF 压缩、视觉版画、非定向拓扑（克莱因瓶）与空间声音合成。

---

## 2.1 可逆气体与时间倒流对比动画

* **源码**：[`gas.py`](./gas.py)（物理引擎）、[`film.py`](./film.py)（手写 GIF89a + LZW 压缩与 PNG 编码）
* **产物**：
  * 对比动画：[`undertow.gif`](./undertow.gif)
  * 终局静态对比：[`after.png`](./after.png)
  * 演化统计数据：[`rewind.tsv`](./rewind.tsv)

**原理拆解**：
* Codex 搭建了一个 144×144 的六向可逆格点气体（Lattice Gas）环面世界，每个格点最多容纳 6 个不同方向的粒子，碰撞规则严格可逆、守恒质量与动量。
* 初始时，在世界中心放置一朵三层花瓣状的高密度粒子纹样。先正向演化 144 步让花瓣彻底消散成均匀混沌，再精准倒流 144 步。
* **左半屏**：没有任何干扰的完美倒流，混沌粒子奇迹般地原路退回、重新凝结成清晰的三层花瓣。
* **右半屏**：只在折返那一瞬间，**偷偷翻转了某一个格子里的一次碰撞手性（顺时针变逆时针）**。微小差异在倒流途中呈雪崩式扩散，回到起点时花瓣已溃散为紫金交错的噪点残影。

<p align="center">
  <img src="./undertow.gif" alt="返潮对比动画 undertow.gif" width="660" />
</p>

<p align="center">
  <img src="./after.png" alt="倒流终点对比图 after.png" width="660" />
</p>

---

## 2.2 差异波前蚀刻画

* **源码**：[`front.py`](./front.py)
* **产物**：
  * 蚀刻版画：[`front.png`](./front.png)
  * 抵达时刻数据：[`arrival.tsv`](./arrival.tsv)

**原理拆解**：
追踪那一次单点碰撞改动第一次波及全图每一个格子的时刻，并计算它比“几何光速（理论最短距离）”**晚到了多少步**。`front.py` 将“迟到步数”映射为青蓝到铁锈橙的冷暖色温，以 8 步为明暗脉冲周期，并用淡金色微点标出将差异带入该格子的入射端口，绘成一张细密的六边形织锦状版画。

<p align="center">
  <img src="./front.png" alt="差异波前蚀刻画 front.png" width="540" />
</p>

---

## 2.3 把世界缝成克莱因瓶

* **源码**：[`fold.py`](./fold.py)（克莱因瓶格点拓扑）、[`fold_scores.py`](./fold_scores.py)（双层展开图与闭合轨道乐谱）
* **产物**：
  * 双层展开波前图：[`folded-front.png`](./folded-front.png)
  * 端口闭合轨道乐谱：[`closed-routes.png`](./closed-routes.png)
  * 轨道周期表：[`closed-routes.tsv`](./closed-routes.tsv)

**原理拆解**：
在普通环面上玩完“返潮”后，Codex 把这个二维世界的南北边界做了一次**水平镜像翻转缝合**——让它变成一个不可定向的**克莱因瓶（Klein bottle）**，同时保持 `(cell, port)` 一一映射、绝不丢失 1 比特信息（依然严格可逆）。
* `folded-front.png` 将克莱因瓶展开两层，让跨越镜像接缝的波前自然衔接；
* `closed-routes.png` 则把无碰撞情况下所有粒子端口的闭合循环轨道逐行排布成一张彩色条纹乐谱。

<p align="center">
  <img src="./folded-front.png" alt="克莱因瓶展开波前 folded-front.png" width="320" />
  &nbsp;&nbsp;&nbsp;
  <img src="./closed-routes.png" alt="端口闭合轨道乐谱 closed-routes.png" width="320" />
</p>

---

## 2.4 波前之歌

* **源码**：[`front_song.py`](./front_song.py)
* **产物**：[`front-song.wav`](./front-song.wav)（立体声 32 kHz）

**原理拆解**：
把差异波前第一次扫过每个格子的瞬间变成声音：
* 每个格子只发声一次，发声时机由抵达步数加上相对扰动源的方位角微调；
* 6 个粒子方向端口分别对应**五度相生律**的 6 个音高（基频 96 Hz，公比 $3/2$）；
* 使用手写的二阶数字谐振器（IIR 滤波器）激发共鸣，并按方向端口的余弦投影分配到立体声左右声道。

---

## 运行方式

```bash
python3 film.py         # 重新生成 undertow.gif / after.png / rewind.tsv
python3 front.py        # 重新生成 front.png / arrival.tsv
python3 fold_scores.py  # 重新生成 folded-front.png / closed-routes.png / closed-routes.tsv
python3 front_song.py   # 重新生成 front-song.wav
```
