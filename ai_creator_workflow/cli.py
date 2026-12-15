"""Command-line interface for ai-creator-workflow."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .core import ARTIFACT_KINDS, STAGES, WorkflowError, Workspace

DEFAULT_ROOT = "./creator-workspace"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-creator-workflow",
        description="AI 内容创作者本地工作流管理工具（local-first, no paid APIs）",
    )
    parser.add_argument(
        "--root",
        default=DEFAULT_ROOT,
        help=f"工作区目录（默认 {DEFAULT_ROOT}）",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="初始化工作区目录")

    p = sub.add_parser("new", help="创建新项目")
    p.add_argument("name", help="项目名称")
    p.add_argument("--description", default="", help="项目描述")
    p.add_argument("--slug", default=None, help="自定义目录名（slug）")

    p = sub.add_parser("list", help="列出所有项目（可按阶段过滤）")
    p.add_argument("--stage", default=None, help=f"阶段过滤: {' / '.join(STAGES)}")

    p = sub.add_parser("show", help="查看项目详情")
    p.add_argument("slug")

    p = sub.add_parser("advance", help="推进到下一个阶段")
    p.add_argument("slug")
    p.add_argument("--note", default="", help="流转备注")

    p = sub.add_parser("stage", help="直接设置项目阶段")
    p.add_argument("slug")
    p.add_argument("stage", help=f"目标阶段: {' / '.join(STAGES)}")
    p.add_argument("--note", default="", help="流转备注")

    p = sub.add_parser("note", help="给项目添加备注")
    p.add_argument("slug")
    p.add_argument("text", nargs="+", help="备注内容")

    p = sub.add_parser("review", help="给项目添加审核记录")
    p.add_argument("slug")
    p.add_argument("text", nargs="+", help="审核意见")
    p.add_argument("--reviewer", default="", help="审核人")

    p = sub.add_parser("artifact", help="管理素材/文案版本")
    art = p.add_subparsers(dest="artifact_command", required=True)
    pa = art.add_parser("add", help="登记一个素材或文案版本")
    pa.add_argument("slug")
    pa.add_argument(
        "kind",
        help="类型: " + " / ".join(
            f"{k}({label})" for k, (label, _s) in ARTIFACT_KINDS.items()
        ),
    )
    pa.add_argument("path", help="文件路径（相对项目目录或任意路径，仅作记录）")
    pa.add_argument("--note", default="", help="版本备注")
    pl = art.add_parser("list", help="列出项目已登记的素材/文案")
    pl.add_argument("slug")

    p = sub.add_parser("checklist", help="查看/勾选文案审核清单")
    p.add_argument("slug")
    p.add_argument("--check", type=int, default=None, help="勾选清单编号")
    p.add_argument("--uncheck", type=int, default=None, help="取消勾选清单编号")

    p = sub.add_parser("report", help="生成项目进度报告（Markdown）")
    p.add_argument("slug", nargs="?", default=None, help="项目 slug；省略则输出全部项目概要")
    p.add_argument("--output", default=None, help="写入文件而不是打印到终端")

    return parser


def _print_checklist(ws: Workspace, slug: str) -> None:
    project = ws.get_project(slug)
    done = sum(1 for i in project["checklist"] if i["done"])
    print(f"文案审核清单 — {project['name']}（{done}/{len(project['checklist'])} 已完成）")
    for item in project["checklist"]:
        mark = "x" if item["done"] else " "
        print(f"  [{mark}] {item['id']:>2}. {item['text']}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    ws = Workspace(args.root)
    try:
        if args.command == "init":
            root = ws.init()
            print(f"工作区已初始化: {root.resolve()}")

        elif args.command == "new":
            project = ws.create_project(args.name, args.description, args.slug)
            print(f"已创建项目: {project['name']} (slug: {project['slug']})")
            print(f"目录: {(ws.root / project['slug']).resolve()}")
            print(ws.summary_line(project))

        elif args.command == "list":
            projects = ws.list_projects(stage=args.stage)
            if not projects:
                print("（暂无项目，用 new 创建第一个）")
            for project in projects:
                print(ws.summary_line(project))

        elif args.command == "show":
            project = ws.get_project(args.slug)
            print(ws.summary_line(project))
            print(f"描述: {project['description'] or '（无）'}")
            print(f"创建时间: {project['created_at']}  最近更新: {project['updated_at']}")
            print("阶段流转:")
            for h in project["history"]:
                print(f"  {h['at']}  {h['from'] or '（创建）'} → {h['to']}")
            counts = {
                label: len(project["artifacts"][kind])
                for kind, (label, _s) in ARTIFACT_KINDS.items()
            }
            print("素材版本数: " + "，".join(f"{k} {v}" for k, v in counts.items()))
            print(f"备注 {len(project['notes'])} 条，审核记录 {len(project['reviews'])} 条")

        elif args.command == "advance":
            project = ws.advance(args.slug, note=args.note)
            print(f"已推进: {project['name']} → {project['stage']}")
            print(ws.summary_line(project))

        elif args.command == "stage":
            project = ws.set_stage(args.slug, args.stage, note=args.note)
            print(f"阶段已设置: {project['name']} → {project['stage']}")
            print(ws.summary_line(project))

        elif args.command == "note":
            ws.add_note(args.slug, " ".join(args.text))
            print("备注已添加。")

        elif args.command == "review":
            ws.add_review(args.slug, " ".join(args.text), reviewer=args.reviewer)
            print("审核记录已添加。")

        elif args.command == "artifact":
            if args.artifact_command == "add":
                entry = ws.add_artifact(args.slug, args.kind, args.path, note=args.note)
                label = ARTIFACT_KINDS[
                    next(k for k in ARTIFACT_KINDS
                         if k == args.kind or ARTIFACT_KINDS[k][0] == args.kind)
                ][0]
                print(f"已登记 {label} v{entry['version']}: {entry['path']}")
            else:
                project = ws.get_project(args.slug)
                for kind, (label, _s) in ARTIFACT_KINDS.items():
                    versions = project["artifacts"][kind]
                    if not versions:
                        print(f"{label}: 暂无")
                    for v in versions:
                        note = f"（{v['note']}）" if v.get("note") else ""
                        print(f"{label} v{v['version']}: {v['path']}{note}")

        elif args.command == "checklist":
            if args.check is not None:
                ws.set_checklist_item(args.slug, args.check, done=True)
            if args.uncheck is not None:
                ws.set_checklist_item(args.slug, args.uncheck, done=False)
            _print_checklist(ws, args.slug)

        elif args.command == "report":
            if args.slug:
                text = ws.report_markdown(args.slug)
            else:
                projects = ws.list_projects()
                if not projects:
                    text = "（暂无项目）\n"
                else:
                    text = "\n".join(ws.summary_line(p) for p in projects) + "\n"
            if args.output:
                Path(args.output).write_text(text, encoding="utf-8")
                print(f"报告已写入: {args.output}")
            else:
                print(text, end="" if text.endswith("\n") else "\n")

    except WorkflowError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
