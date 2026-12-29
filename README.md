# Lecture Skills · 课程录屏分章与字幕制作

把网课或会议录屏整理成按章播放的课程视频。Codex 先转写讲课内容，把带时间码的章节目录和裁剪前后对比图一起发给你。你确认范围和取景后，它再裁掉会议界面、校对字幕，导出视频和可编辑的字幕文件。

**[下载 v1.2.0-rc2 安装包](https://github.com/RanOrz/lecture-skills/releases/download/v1.2.0-rc2/lecture-skills.zip)** · [安装](#安装) · [使用方法](#使用方法) · [运行环境](#运行环境)

**v1.2.0-rc2 是预发布版。** 本版新增统一任务入口、语音分块缓存、章节断点恢复和质量报告。[查看发布记录](https://github.com/RanOrz/lecture-skills/releases/tag/v1.2.0-rc2) · [下载上一稳定版 v1.1.0](https://github.com/RanOrz/lecture-skills/releases/download/v1.1.0/lecture-skills.zip)

## 三步开始

1. 下载上方 ZIP，交给能执行本地脚本的 Codex，按下方[安装说明](#安装)同时安装两个技能。
2. 附上视频或给出本地路径，发送「用 $lecture-workflow 处理这节课，先给我章节和裁剪对比图」。
3. 检查画面和目录，回复「全部」或章节编号。默认在桌面按章生成 MP4、SRT、分段笔记和质量报告。

首次使用需联网下载缺失的依赖和模型。安装包不含模型权重。使用已有字幕直接制作视频可跳过语音模型。

## 同一段课，处理前后

**A · 原始录屏，2160 × 1080**

课件上方有工具栏，右侧是参会人列表。示例中的头像、姓名和共享人信息已打码。

![原始会议录屏，含工具栏、参会人列表和大片黑边](lecture-cut/assets/A-before.png)

**B · 固定模板示例，1488 × 676**

同一时刻的画面保留完整课件，去掉工具栏、参会人列表和多余黑边。字幕在底部居中显示，黑底宽度随文字调整。

![裁剪后的雅思听力课件，底部显示黑底白字字幕](lecture-cut/assets/B-after.png)

> 示例图已单独脱敏。处理其他视频时，请检查裁剪范围内是否仍有个人信息。当前流程不自动为新视频中的人脸或姓名打码。

## 两个 Skill 分别做什么

| 入口 | 适用场景 | 主要功能 |
| --- | --- | --- |
| [lecture-workflow](lecture-workflow/SKILL.md) | 整节课，章节与取景一起确认 | 音轨识别、章节与小节整理、时间码、摘要、转写稿、确认范围、批量导出 |
| [lecture-cut](lecture-cut/SKILL.md) | 直接做字幕版或试剪 | 自动识别、动态跟随或固定裁剪、校对中英文和数字、逐词对齐、按句显示字幕、导出 MP4 和 SRT |

完整流程由 Codex 负责内容分析和校对，本地脚本负责音视频处理与时间对齐。字幕保留原声，逐词时间用于确定每句话的显示区间。已有 SRT 时可以直接提供。

## 安装

需要能读取本地文件、运行脚本的 Codex 环境。第一次安装或下载缺失资源时需要联网。

### 用 Codex 安装

1. 下载 [lecture-skills.zip](https://github.com/RanOrz/lecture-skills/releases/download/v1.2.0-rc2/lecture-skills.zip)，将 ZIP 作为附件交给 Codex。
2. 发送下面这句话。

> 请检查并安装附件里的 lecture-workflow 和 lecture-cut，把两个目录并排放在我的 Codex 个人技能目录里，然后检查运行环境。

3. 若当前会话没有识别到新技能，打开新会话再调用。可发送「检查 lecture-workflow 和 lecture-cut 是否已安装，确认可以运行 pipeline.py --help，先不要处理视频」。

升级时请先完成旧任务，备份自行改动的文件，再用同一版本替换两个技能目录。旧版任务没有新版的状态记录，无法直接断点恢复。

### 手动安装

解压 ZIP，将两个文件夹直接放入 `$CODEX_HOME/skills`。没有设置 `CODEX_HOME` 时，macOS 和 Linux 默认使用 `~/.codex/skills`，Windows 默认使用 `%USERPROFILE%\.codex\skills`。两个文件夹应处于同一级，保留内部结构。

```text
skills/
├── lecture-workflow/
│   ├── SKILL.md
│   ├── agents/
│   ├── assets/
│   └── scripts/
└── lecture-cut/
    ├── SKILL.md
    ├── agents/
    ├── assets/
    └── scripts/
```

## 使用方法

### 整节课按章节导出

上传视频，可同时附上课程笔记作为分段参考。发送以下指令。

```text
用 $lecture-workflow 处理这段课程录像。
请把章节目录和裁剪前后对比图一起给我看，等我确认后再剪。
```

查看目录和对比图后，回复编号或“全部”即接受展示的取景。要换取景，可先要求重新预览。编号以本次生成的目录为准。

| 回复 | 导出结果 |
| --- | --- |
| `全部` | 每个一级章节独立成片。单独列出的开场也会单独导出 |
| `1、3` | 只导出第 1 章和第 3 章 |
| `2.3` | 只导出第 2 章的第 3 个小节 |
| `合并整片` | 全部内容保存在同一个视频中 |

结果默认放在桌面的 **源文件名-课程成片** 文件夹。每章都有烧录字幕的 MP4 和一份从本章起点计时的 UTF-8 SRT，另附 Markdown 分段笔记和质量报告。重名时新建带版本号的目录。

```text
听力第一讲-课程成片/
├── 00-开场.mp4
├── 00-开场.srt
├── 01-基本规则.mp4
├── 01-基本规则.srt
├── 分段笔记.md
└── quality.json
```

### 中断后继续

保留原片和任务目录。在原会话里发送「查看上次 lecture-workflow 任务的进度，修复失败原因后从断点继续」。换了会话时，请同时提供包含 `state.json` 的原任务目录路径。

程序会核验已完成的章节，复用有效的语音分块和成片缓存。中断的那一章会从章首重做。遇到尚未确认的章节或取景，助手会等待你的选择。完成后再次恢复只核对交付结果。缓存可能额外占用约一套成片的空间。

### 自动识别与动态裁剪

默认输出 **1280 × 720**。OpenCV 在原片多处采样，估计共享窗口和课件边界。Codex 查看原图与候选框，核对工具栏、会议侧栏和页脚。确认后，程序逐帧检测页面，平滑跟随平移和缩放，等比显示，必要时补浅灰边。

| 你可以这样回复 | 效果 |
| --- | --- |
| 全部 | 按预览方案，每章单独导出 |
| 第 2 章，用固定框，先看预览 | 锁定取景范围，适合老师频繁拖动画面的情况 |
| 全部，改成 1920 × 1080 | 先更新尺寸预览，保留所选章节 |
| 用旧版 1488 × 676 固定模板 | 核对录屏布局后复用原有模板 |

**适用范围** 主要针对浅色课件和灰色画布。页面边界不可靠时，保留确认过的共享区域。共享区本身不稳定时先展示全画面候选，可能含参会人，需检查后改为固定框或分段取景。原片中已经移出屏幕的笔迹无法恢复。静帧对比图展示候选范围，实际视频会做时间平滑。

<details>
<summary>手动检查取景参数</summary>

在仓库根目录运行以下命令，输入替换为自己的文件。输出目录须为新目录。Windows 将 sh 入口换为 PowerShell 的 run.ps1。

```sh
sh lecture-cut/scripts/run.sh framing.py "课程.mp4" preview
sh lecture-cut/scripts/run.sh framing.py "课程.mp4" fixed-preview --fixed --viewport 1488:676:148:246 --size 1488x676
```

第二条只适用于与旧示例相同的录屏。坐标顺序为宽、高、左、上。查看生成的 JPG，左图绿框标记保留范围，右图展示效果。独立剪辑确认后，向 render.py 传入 `--framing preview/framing.json --confirmed "$ID"`，ID 取自本次展示的独立取景编号。预览含原始会议信息，请勿直接公开分享。

</details>

### 先看裁剪效果

```text
用 $lecture-cut 先试剪前 30 秒，保留完整课件和原声，底部加黑底白字字幕。
```

### 已有字幕

```text
用 $lecture-cut 处理视频，使用我附上的 SRT，检查时间同步后导出。
```

单独调用 `lecture-cut` 默认处理整段，输出位置可在指令中指定。示例模板适用于课件在左、参会区在右的录屏。其他布局需要根据实际画面确认裁剪框。遇到切换共享窗口或移动课件的录像，建议先试剪。

## 运行环境

- **首次运行**会检查现有 Python、FFmpeg、FFprobe、字体和OpenCV、NumPy、Pillow 等任务依赖。缺少 Python 时启动器会尝试通过 uv 获取 Python 3.11。缺失依赖安装在用户目录，后续优先复用缓存。宿主可能要求授权联网和写入。
- **Apple 芯片 Mac** 优先用 MLX 和 Metal。Qwen3-ASR 1.7B 负责转写，Qwen3 ForcedAligner 0.6B 负责对齐。两个模型权重合计约 5.9 GB，分阶段下载。
- **CPU 路径** 使用 Whisper，默认 medium 权重约 1.5 GB。只用现成字幕渲染时可跳过语音模型。请另留出依赖、临时文件和成片空间。
- **平台验证** 已在 Apple 芯片 Mac 上测试。Windows x64 和 Linux 提供启动脚本，尚未实机验证。没有 Python 和 uv 时，macOS/Linux 的引导步骤需要 sh、curl、unzip 和 SHA-256 校验工具，Windows 需要可运行脚本的 PowerShell。
- **数据与下载** 音视频处理脚本在本地运行。安装时可能访问 PyPI、uv 的 Python 分发源、npm、Hugging Face、Whisper 模型源以及 Noto 字体仓库。提交给 Codex 的附件和文本按所使用的 Codex 环境处理。安装包不含课程原片或模型权重。

## 环境检查与常见问题

可在项目根目录运行以下命令查看系统、可用空间及缓存。启动器在没有 Python 时会先准备解释器，检查命令本身不会下载语音模型。

**macOS / Linux**

```sh
sh lecture-workflow/scripts/run.sh runtime.py check
```

**Windows PowerShell**

```powershell
& .\lecture-workflow\scripts\run.ps1 runtime.py check
```

- **找不到技能**。检查两个 `SKILL.md` 是否分别位于个人技能目录下的第一层技能文件夹中，避免额外嵌套 ZIP 解压目录。
- **首次下载失败**。核对网络、磁盘空间、下载来源和用户目录权限。修复后重试同一任务。工具默认放在 `~/.lecture-skills`，可用 `LECTURE_HOME` 更改。
- **Metal 不可用或内存有限**。设置 `LECTURE_BACKEND=whisper` 切换到 CPU。可为识别和对齐设置 `LECTURE_WHISPER=small`，较小模型可能降低识别准确度。
- **发布课程前**。建议复核专有名词、数字、英文例句、各章首尾和隐私信息。独立 SRT 可用于后续修改，修改后需重新渲染才会更新视频中的字幕。

## 质量检查和命令行用法

- 先用 framing.py 生成预览。独立剪辑采用它打印的独立取景编号。分章任务由 pipeline.py 调用预览与校验，采用联合确认编号。用户仍只需回复“全部”或章节号。
- 编号关联取景配置、预览图片、裁剪与验收代码、质量配置，联合编号还关联章节表。它用于发现文件变化，不能证明真人已确认。原片通过路径、大小和修改时间核对。修改方案须重新预览。
- 批量导出先检查每章字幕的切点、宽度和时间轴。全部通过才开始编码。若有一章失败，整批不交付，可修复后恢复。预览、笔记及校对稿保留在原工作目录。
- 每章检查音视频轨道、尺寸及时间差（默认 0.2 秒），抽查三帧是否疑似有灰边。灰边提示不阻断导出。仍需人工检查板书遮挡、隐私、语义和口型同步。
- 成片目录内 quality.json 记录每章时间、抽帧警告、文件校验值及部分运行环境。它是成功批次的验收报告。失败详情见终端。
- 默认参数见 lecture-cut/scripts/quality.json。图像环境使用 Python 3.11 自动安装时固定 Pillow 12.3.0、OpenCV Headless 5.1.0.95 和 NumPy 2.4.6。已有环境不匹配时可能新建隔离环境并下载依赖。系统字体、FFmpeg 和模型依赖仍可能因平台而异。无 OpenCV 时可用 --fixed --viewport 指定固定框。

### 分章任务的统一入口和恢复

可直接对助手说「用 lecture-workflow 处理视频」「查看上次任务进度」「继续上次任务」。下列是助手使用的命令。W 是 lecture-workflow/scripts 绝对路径，JOB 是新的任务目录绝对路径，VIDEO 是原片绝对路径。每条命令按阶段执行，章节整理、用户确认和字幕校对需要单独完成。Windows 用 run.ps1 启动。

```sh
sh "$W/run.sh" pipeline.py "$JOB" start "$VIDEO"
# 助手根据音频识别.jsonl 编写 chapters.json，检查预览
sh "$W/run.sh" pipeline.py "$JOB" review
# 展示章节与预览后等用户选择，将该次联合编号赋给 ID
sh "$W/run.sh" pipeline.py "$JOB" confirm "$ID" 全部
# 助手准备语音校对.jsonl，运行对齐并检查校对.srt
sh "$W/run.sh" pipeline.py "$JOB" align
sh "$W/run.sh" pipeline.py "$JOB" export
# 中断后使用原任务目录
sh "$W/run.sh" pipeline.py "$JOB" status
sh "$W/run.sh" pipeline.py "$JOB" resume
```

- start 支持 --asr 已有分块稿.jsonl、--language 和 --root。需要调整预览时使用 preview 加取景参数，再 review 并确认。已有准确的校对.srt 可跳过首次 align。
- state.json 保存进度。resume 重试中断的阶段，遇到人工步骤会等待。语音处理仍会加载模型和读取音频，匹配的分块跳过推理。未完成的章节从章首重新编码，已完成章节先验证文件和参数。修改某章字幕只使相关章节缓存失效。原片变化需新建任务。
- 完成后再次 resume 会复核交付报告和成片，不重复生成。任务目录保留语音、字幕、预览和视频缓存，可能额外占用约一套成片空间。妥善保护这些文件，确认交付且不再恢复后可清理独立任务目录，保留原片和成片。请勿并行运行同一个任务。

在安装上述图像依赖的环境中，从仓库根目录执行 `python -B -m unittest discover -s tests` 运行回归测试。
