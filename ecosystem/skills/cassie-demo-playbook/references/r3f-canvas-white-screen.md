# 3D（@react-three/fiber）点击/交互后 canvas 白屏：定位与修复

## 症状
- 页面 DOM（侧栏、轨迹、按钮）都正常，只有 3D 区域变成**纯浅色/空白**。
- 常见触发：点击房间/模型、鼠标移到 mesh 上、切换某些内部状态之后。
- 截图对比：点击前正常，点击后整块 canvas 空。

## 高频根因（按概率排序）
1. **`<Canvas camera={{...}}>`/`style={{...}}`/`gl={{...}}`/`dpr={[...]}` 用行内对象字面量**：父组件每次重渲染都会生成新对象，r3f 认为相机/渲染器配置变化 → 重建相机/上下文 → 出现空白帧甚至持续空白。**修复：提到模块级常量**（`const CAM = {...}`）。这是 CASSIE 里第一怀疑项。
2. **用组件内部 state 驱动 Canvas 子树 props**（如把 `pickedId` 传给 mesh 改 emissive）：state 变化 → 父组件重渲染 → Canvas 子树重渲染，叠加根因 1 就白屏。**修复：优先不把交互结果放进 state 去驱动 Canvas；必须高亮时用 ref 直接改材质（`material.emissive.set(...)`），不要走 props。**
3. **drei `<Html>` 在卸载/重挂时报 `removeChild`**：频繁重渲染的 3D 场景尽量不用 `Html`，文字改用 `CanvasTexture` 贴图（CASSIE 的 FloorText 就是这样）。
4. **mesh 指针事件里 `e.stopPropagation()` 与 OrbitControls 抢占**：一般只是交互失效，不至于白屏，但配合 1/2 会放大问题。

## 定位步骤（CDP）
1. 确认跑的是**最新 dist**：导航时加 cache-bust（`http://host/?v=<时间戳>`），否则你会一直测旧构建。
2. 点击前后各截一帧，确认是"整块 canvas 空"而不是数据问题。
3. `Runtime.evaluate` 读 `document.querySelector('canvas').getBoundingClientRect()`，确认 canvas 仍在、尺寸正常（若被移除=组件崩了）。
4. 打开 `Log.enable`/`Runtime` 捕获 console 错误；若 `err=none` 但画面空，基本是渲染层（根因 1/2）。

## 修复顺序（CASSIE 已验证）
1. **先把交互事件整体移除**（`onPointerDown/Over/Out` 删掉），确认白屏消失 → 保住稳定基线。
2. 再把 `camera/style/gl/dpr` 改成模块常量，重测；若仍白，继续排查内部 state。
3. 若一定要"点击看详情"：用**Canvas 外的普通 DOM 浮层** + 事件里直接操作 DOM（`document.getElementById(...).style.display`），**不 setState**，避免 Canvas 重渲染。仍不稳就放弃该功能，写进"已知限制"。
4. 高亮选中：改用 `useRef` 保存 mesh material，在事件回调里 `ref.current.emissive.set('#1d4ed8')`，不走 React state。

## 交付口径
- 稳定版通过点击/切换/滚动压力测试后再交付。
- 若有被迫回退的功能，在 README/decisions 明确写"已知限制 + 原因"，不要声称已实现。
