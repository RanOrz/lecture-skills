# Lecture Skills · 课程录屏分章与字幕制作

把网课或会议录屏整理成按章播放的课程视频。Codex 先转写讲课内容，把带时间码的章节目录和裁剪前后对比图一起发给你。你确认范围和取景后，它再裁掉会议界面、校对字幕，导出视频和可编辑的字幕文件。

**[下载完整安装包](https://github.com/RanOrz/lecture-skills/releases/latest/download/lecture-skills.zip)** · [安装](#安装) · [使用方法](#使用方法) · [运行环境](#运行环境)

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

1. 下载 [lecture-skills.zip](https://github.com/RanOrz/lecture-skills/releases/latest/download/lecture-skills.zip)，将 ZIP 作为附件交给 Codex。
2. 发送下面这句话。

> 请检查并安装附件里的 lecture-workflow 和 lecture-cut，把两个目录并排放在我的 Codex 个人技能目录里，然后检查运行环境。

3. 若当前会话没有识别到新技能，打开新会话再调用。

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

结果默认放在桌面的 **源文件名-课程成片** 文件夹。每章都有烧录字幕的 MP4 和一份从本章起点计时的 UTF-8 SRT，另附 Markdown 分段笔记。重名时新建带版本号的目录。

```text
听力第一讲-课程成片/
├── 00-开场.mp4
├── 00-开场.srt
├── 01-基本规则.mp4
├── 01-基本规则.srt
└── 分段笔记.md
```

### 自动识别与动态裁剪 · v1.1.0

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

第二条只适用于与旧示例相同的录屏。坐标顺序为宽、高、左、上。查看生成的 JPG，左图绿框标记保留范围，右图展示效果。确认后将对应的 `--framing preview/framing.json` 传给导出脚本。预览含原始会议信息，请勿直接公开分享。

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
