# ai-creator-workflow

A local-first workflow manager for AI content creators. Track multiple
video/script projects through a fixed production pipeline — from studying
the source material to publishing — with plain JSON files on your own disk.
No accounts, no paid APIs, no third-party dependencies: Python 3.10+
standard library only.

**Features**

- Create and manage many content projects in parallel; filter by stage.
- Auto-generated project directory structure
  (`materials/`, `drafts/`, `reviews/`, `revisions/`, `final/`).
- Versioned artifact records for source material, first draft, review
  notes, revised draft, and final draft （原始素材 / 第一版文案 / 审核意见 /
  修改稿 / 最终稿）.
- Eight-stage pipeline: 原片学习 → 初稿制作 → 剧情准确性审核 → 叙事逻辑审核 →
  文案修改 → 配音与剪辑 → 最终验收 → 发布， with a timestamped history log.
- Per-project notes and review records.
- A standardized script-review checklist （文案审核清单）, generated per
  project and checkable from the CLI.
- Progress reports as Markdown, plus a terminal summary with % complete.
- All data in human-readable JSON (`index.json` + per-project
  `project.json`) — easy to back up, diff, or put under git.

## Install

```bash
git clone https://github.com/xufeng5200-netizen/ai-creator-workflow.git
cd ai-creator-workflow
pip install .
```

Or run without installing, from the repo root:

```bash
python -m ai_creator_workflow --help
```

## Quick start

```bash
# Create a project (workspace defaults to ./creator-workspace)
ai-creator-workflow new "悬疑剧解说 EP01" --slug mystery-ep01 --description "第一集解说"

# Register artifacts as you produce them
ai-creator-workflow artifact add mystery-ep01 material materials/ep01.mp4 --note 原片
ai-creator-workflow artifact add mystery-ep01 draft drafts/v1.md

# Move through the pipeline
ai-creator-workflow advance mystery-ep01 --note 原片学习完成
ai-creator-workflow stage mystery-ep01 剧情准确性审核

# Notes, reviews, checklist
ai-creator-workflow note mystery-ep01 片头钩子用第12分钟的反转
ai-creator-workflow review mystery-ep01 人物关系无误 --reviewer 审核
ai-creator-workflow checklist mystery-ep01 --check 1

# See everything / generate a report
ai-creator-workflow list
ai-creator-workflow list --stage 初稿制作
ai-creator-workflow report mystery-ep01 --output report.md
```

Use `--root <dir>` before the subcommand to keep the workspace somewhere
else: `ai-creator-workflow --root D:\creator-workspace list`.

A runnable end-to-end demo lives in [`examples/demo.py`](examples/demo.py):

```bash
python examples/demo.py
```

---

## 中文使用说明

面向 AI 内容创作者的本地生产工作流管理工具。多个项目并行管理，数据全部
保存在本地 JSON 文件中，不依赖任何付费 API，Python 3.10+ 标准库即可运行
（Windows 10/11、macOS、Linux 均可）。

### 安装

```bash
pip install .
# 或不安装直接运行：
python -m ai_creator_workflow --help
```

### 常用命令

| 命令 | 说明 |
| --- | --- |
| `init` | 初始化工作区（默认 `./creator-workspace`，可用 `--root` 指定） |
| `new <名称> [--slug 目录名] [--description 描述]` | 创建项目，自动生成目录结构和审核清单 |
| `list [--stage 阶段]` | 列出全部项目及进度，可按阶段过滤 |
| `show <slug>` | 查看项目详情、流转记录、素材版本数 |
| `advance <slug> [--note 备注]` | 推进到下一个阶段 |
| `stage <slug> <阶段> [--note 备注]` | 直接设置阶段 |
| `note <slug> <内容>` | 添加备注 |
| `review <slug> <意见> [--reviewer 审核人]` | 添加审核记录 |
| `artifact add <slug> <类型> <路径> [--note 备注]` | 登记素材/文案版本（类型可用英文或中文，如 `draft` 或 `第一版文案`） |
| `artifact list <slug>` | 列出已登记的素材与文案版本 |
| `checklist <slug> [--check 编号] [--uncheck 编号]` | 查看/勾选文案审核清单 |
| `report [slug] [--output 文件]` | 生成 Markdown 进度报告；不带 slug 输出全部项目概要 |

### 制作阶段

原片学习 → 初稿制作 → 剧情准确性审核 → 叙事逻辑审核 → 文案修改 →
配音与剪辑 → 最终验收 → 发布。每次流转都会带时间戳记入项目历史；
进度百分比按阶段计算（原片学习 0%，发布 100%）。

### 项目目录结构

```
creator-workspace/
  index.json            # 全部项目索引
  mystery-ep01/
    project.json        # 项目全部数据（阶段/历史/备注/审核/版本/清单）
    checklist.md        # 文案审核清单（自动生成）
    materials/          # 原始素材
    drafts/             # 第一版文案
    reviews/            # 审核意见
    revisions/          # 修改稿
    final/              # 最终稿
```

把实际文件放进对应子目录，再用 `artifact add` 登记路径和版本即可；
工具只记录路径，不会移动或修改你的文件。

### 故障排除

- **找不到项目**：先用 `list` 确认 slug；中文项目名若未指定 `--slug`，
  目录名会是 `project-<短哈希>`，建议创建时用 `--slug` 指定英文目录名。
- **阶段名报错**：阶段必须与八个标准阶段完全一致（如 `剧情准确性审核`），
  可用 `list --help` 查看。
- **数据备份/迁移**：整个工作区目录就是全部数据，复制走即可；
  `project.json` 是纯文本 JSON，可直接查看或纳入 git 管理。
- **Windows 中文乱码**：在 PowerShell 中先执行 `chcp 65001`，
  或使用 Windows Terminal。

### 运行测试

```bash
python -m unittest discover -s tests -v
```

## License

[MIT](LICENSE) © xufeng
