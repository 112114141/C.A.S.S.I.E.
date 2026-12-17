# CDP 直连 Chrome：逐帧录屏 + ffmpeg 烧中文字幕

浏览器自动化编排层（Playwright MCP / browser_agent）卡住或限时不够时，直接连 Chrome 的 DevTools 协议最省心。前置：Chrome 以 `--remote-debugging-port=9333` 启动（可用 `cdp_lib.ps1` 的 `Get-Tabs/New-Ws/Send-Json/Recv-Json/Invoke-Eval/Invoke-Navigate/Invoke-BringToFront`）。

## 录制流程
1. `Page.enable` → `Invoke-Navigate "http://host:port/?v=<时间戳>"`（**cache-bust 必做**）→ 等首屏渲染 7–9s。
2. 用 `Stopwatch` 计时循环：每 ~0.3–0.5s 调 `Page.captureScreenshot {format:'jpeg', quality:82}` 写 `frames/frame_00001.jpg...`，同时把**真实时间戳**记进 `frames.json`（`[{f,t},...]`）。
3. 按"经过秒数"调度动作（切换视图/运行场景）：`if (elapsed>=$t && !done) { Eval clickJS; done=true }`。
   - **中文按钮文字**：PowerShell 5.1 读 .ps1 默认 ANSI，直接写中文会乱码。JS 里用 `\uXXXX` 转义（如"分层展开"=`\u5206\u5c42\u5c55\u5f00`），或把脚本存成 UTF-8 BOM。
4. 录完把 `frames.json` 用**无 BOM 的 UTF-8** 写盘（`[IO.File]::WriteAllText(path,json,(New-Object System.Text.UTF8Encoding($false)))`），否则 Python `json.load` 会因 BOM 报错。

## 合成（scripts/make_video.py）
- 按相邻帧真实时间戳生成 concat demuxer 清单（`file 'frames/xx.jpg'` + `duration <dt>`，最后重复一帧）。
- 字幕写 `subs.srt`（UTF-8），时间点与动作调度对齐。
- ffmpeg 命令（imageio-ffmpeg 自带 ffmpeg 可执行文件）：
  `-f concat -safe 0 -i concat.txt -vf "fps=30,scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black,subtitles=subs.srt:force_style='FontName=Microsoft YaHei,FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=40'" -c:v libx264 -preset medium -crf 22 -pix_fmt yuv420p -movflags +faststart -an out.mp4`
- 用 `force_original_aspect_ratio=decrease + pad` 而不是硬拉伸，避免画面变形。

## 验收
- `ffmpeg -i out.mp4` 看 Duration/分辨率/码率；`-ss N -frames:v 1` 抽 2–3 帧目检字幕不溢出、画面不白屏。
- 官方 DEMO 要求：1080P、≤5min、≤500MB、必须字幕。

## Windows 踩坑清单
- 路径用绝对路径；ffmpeg 从 `imageio_ffmpeg.get_ffmpeg_exe()` 取（pip 装 `imageio-ffmpeg`）。
- `head -c`/管道截断会让部分库报 OSError，录/合成时避免。
- 相对路径 `_tmp_xxx` 在当前 shell workdir 下不存在时，ffmpeg 写文件会 "No such file or directory"——统一绝对路径。
