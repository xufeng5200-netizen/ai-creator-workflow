"""Runnable demo: creates two projects and walks one through the workflow.

Usage:
    python examples/demo.py [workspace-dir]

Defaults to ./demo-workspace. Safe to re-run: existing demo projects are
reused instead of recreated.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ai_creator_workflow import WorkflowError, Workspace  # noqa: E402


def main() -> int:
    root = sys.argv[1] if len(sys.argv) > 1 else "demo-workspace"
    ws = Workspace(root)
    ws.init()

    for name, desc, slug in [
        ("悬疑剧解说 EP01", "第一集剧情解说文案", "mystery-ep01"),
        ("悬疑剧解说 EP02", "第二集剧情解说文案", "mystery-ep02"),
    ]:
        try:
            ws.create_project(name, description=desc, slug=slug)
            print(f"已创建: {name} ({slug})")
        except WorkflowError:
            print(f"已存在，跳过创建: {name} ({slug})")

    slug = "mystery-ep01"
    project = ws.get_project(slug)
    if project["stage"] == "原片学习":
        ws.add_artifact(slug, "material", "materials/ep01.mp4", note="原片")
        ws.add_note(slug, "片头钩子用第 12 分钟的反转")
        ws.advance(slug, note="原片学习完成")
        ws.add_artifact(slug, "draft", "drafts/v1.md", note="第一版文案")
        ws.advance(slug, note="初稿完成，送审")
        ws.add_review(slug, "人物关系无误，第 3 段节奏可再快一点", reviewer="审核")
        ws.set_checklist_item(slug, 1, done=True)
        ws.set_checklist_item(slug, 2, done=True)

    print("\n全部项目:")
    for p in ws.list_projects():
        print(" ", ws.summary_line(p))

    print("\n" + ws.report_markdown(slug))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
