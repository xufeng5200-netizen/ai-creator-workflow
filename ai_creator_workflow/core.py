"""Core logic for ai-creator-workflow.

Local-first, standard-library only. All state lives in plain JSON files
inside a workspace directory chosen by the user:

    <root>/
      index.json
      <project-slug>/
        project.json
        materials/   原始素材
        drafts/      第一版文案
        reviews/     审核意见
        revisions/   修改稿
        final/       最终稿
        checklist.md 文案审核清单（由 project.json 生成，可随时重建）
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STAGES: list[str] = [
    "原片学习",
    "初稿制作",
    "剧情准确性审核",
    "叙事逻辑审核",
    "文案修改",
    "配音与剪辑",
    "最终验收",
    "发布",
]

# Artifact kinds: key -> (Chinese label, subdirectory)
ARTIFACT_KINDS: dict[str, tuple[str, str]] = {
    "material": ("原始素材", "materials"),
    "draft": ("第一版文案", "drafts"),
    "review": ("审核意见", "reviews"),
    "revision": ("修改稿", "revisions"),
    "final": ("最终稿", "final"),
}
# Accept the Chinese labels as aliases on the CLI.
ARTIFACT_ALIASES: dict[str, str] = {label: key for key, (label, _) in ARTIFACT_KINDS.items()}

PROJECT_DIRS: list[str] = ["materials", "drafts", "reviews", "revisions", "final"]

CHECKLIST_ITEMS: list[str] = [
    "剧情事实与原片一致，无虚构情节",
    "人物姓名、关系、时间线准确",
    "开头 3 秒有钩子，能留住观众",
    "叙事逻辑通顺，因果关系清楚",
    "无重复啰嗦段落，节奏紧凑",
    "口语化表达，适合配音朗读",
    "无错别字、无语病",
    "敏感词与平台违禁词已排查",
    "结尾有互动引导（评论/关注/下集预告）",
    "标题与封面文案已确定",
]


class WorkflowError(Exception):
    """Raised for user-facing errors (unknown project, bad stage, ...)."""


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def slugify(name: str) -> str:
    """Turn a project name into a filesystem-safe slug.

    ASCII names keep their words; names with no ASCII letters/digits
    (e.g. pure Chinese) fall back to a stable short hash so the same
    name always maps to the same slug.
    """
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized).strip("-").lower()
    if slug:
        return slug
    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
    return f"project-{digest}"


def resolve_artifact_kind(kind: str) -> str:
    if kind in ARTIFACT_KINDS:
        return kind
    if kind in ARTIFACT_ALIASES:
        return ARTIFACT_ALIASES[kind]
    valid = ", ".join(list(ARTIFACT_KINDS) + list(ARTIFACT_ALIASES))
    raise WorkflowError(f"未知素材类型: {kind}（可选: {valid}）")


class Workspace:
    """A directory holding many content projects."""

    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser()

    # ---------- low-level helpers ----------
    @property
    def index_path(self) -> Path:
        return self.root / "index.json"

    def init(self) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.index_path.exists():
            self._write_index({"projects": []})
        return self.root

    def _read_index(self) -> dict[str, Any]:
        if not self.index_path.exists():
            return {"projects": []}
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def _write_index(self, index: dict[str, Any]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.index_path.write_text(
            json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    def _project_dir(self, slug: str) -> Path:
        return self.root / slug

    def _project_path(self, slug: str) -> Path:
        return self._project_dir(slug) / "project.json"

    def _save_project(self, project: dict[str, Any]) -> None:
        project["updated_at"] = _now()
        path = self._project_path(project["slug"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(project, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        index = self._read_index()
        entry = {
            "slug": project["slug"],
            "name": project["name"],
            "stage": project["stage"],
            "updated_at": project["updated_at"],
        }
        projects = [p for p in index["projects"] if p["slug"] != project["slug"]]
        projects.append(entry)
        projects.sort(key=lambda p: p["slug"])
        self._write_index({"projects": projects})

    # ---------- project CRUD ----------
    def create_project(
        self, name: str, description: str = "", slug: str | None = None
    ) -> dict[str, Any]:
        self.init()
        slug = slugify(slug) if slug else slugify(name)
        if self._project_path(slug).exists():
            raise WorkflowError(f"项目已存在: {slug}（换个名字或用 --slug 指定）")
        project_dir = self._project_dir(slug)
        for sub in PROJECT_DIRS:
            (project_dir / sub).mkdir(parents=True, exist_ok=True)
            keep = project_dir / sub / ".gitkeep"
            keep.touch(exist_ok=True)
        now = _now()
        project: dict[str, Any] = {
            "name": name,
            "slug": slug,
            "description": description,
            "stage": STAGES[0],
            "created_at": now,
            "updated_at": now,
            "history": [{"from": None, "to": STAGES[0], "at": now, "note": "项目创建"}],
            "notes": [],
            "reviews": [],
            "artifacts": {kind: [] for kind in ARTIFACT_KINDS},
            "checklist": [
                {"id": i + 1, "text": text, "done": False, "done_at": None}
                for i, text in enumerate(CHECKLIST_ITEMS)
            ],
        }
        self._save_project(project)
        self.write_checklist_file(project)
        return project

    def get_project(self, slug: str) -> dict[str, Any]:
        path = self._project_path(slugify(slug))
        if not path.exists():
            # Also try the raw value, in case the slug was given verbatim.
            path = self._project_path(slug)
        if not path.exists():
            raise WorkflowError(f"找不到项目: {slug}（用 list 查看已有项目）")
        return json.loads(path.read_text(encoding="utf-8"))

    def list_projects(self, stage: str | None = None) -> list[dict[str, Any]]:
        if stage is not None and stage not in STAGES:
            raise WorkflowError(f"未知阶段: {stage}（可选: {', '.join(STAGES)}）")
        projects = []
        for entry in self._read_index()["projects"]:
            try:
                project = self.get_project(entry["slug"])
            except WorkflowError:
                continue
            if stage is None or project["stage"] == stage:
                projects.append(project)
        return projects

    # ---------- workflow ----------
    def set_stage(
        self, slug: str, stage: str, note: str = ""
    ) -> dict[str, Any]:
        if stage not in STAGES:
            raise WorkflowError(f"未知阶段: {stage}（可选: {', '.join(STAGES)}）")
        project = self.get_project(slug)
        old = project["stage"]
        if old == stage:
            raise WorkflowError(f"项目已经处于阶段「{stage}」")
        project["stage"] = stage
        project["history"].append(
            {"from": old, "to": stage, "at": _now(), "note": note}
        )
        self._save_project(project)
        return project

    def advance(self, slug: str, note: str = "") -> dict[str, Any]:
        project = self.get_project(slug)
        idx = STAGES.index(project["stage"])
        if idx >= len(STAGES) - 1:
            raise WorkflowError(f"项目已处于最后阶段「{STAGES[-1]}」，无法再推进")
        return self.set_stage(slug, STAGES[idx + 1], note=note)

    # ---------- notes / reviews / artifacts ----------
    def add_note(self, slug: str, text: str) -> dict[str, Any]:
        project = self.get_project(slug)
        project["notes"].append({"text": text, "at": _now()})
        self._save_project(project)
        return project

    def add_review(
        self, slug: str, text: str, reviewer: str = ""
    ) -> dict[str, Any]:
        project = self.get_project(slug)
        project["reviews"].append(
            {
                "text": text,
                "reviewer": reviewer,
                "stage": project["stage"],
                "at": _now(),
            }
        )
        self._save_project(project)
        return project

    def add_artifact(
        self, slug: str, kind: str, path: str, note: str = ""
    ) -> dict[str, Any]:
        kind = resolve_artifact_kind(kind)
        project = self.get_project(slug)
        versions = project["artifacts"][kind]
        entry = {
            "path": path,
            "version": len(versions) + 1,
            "note": note,
            "added_at": _now(),
        }
        versions.append(entry)
        self._save_project(project)
        return entry

    # ---------- checklist ----------
    def set_checklist_item(
        self, slug: str, item_id: int, done: bool = True
    ) -> dict[str, Any]:
        project = self.get_project(slug)
        for item in project["checklist"]:
            if item["id"] == item_id:
                item["done"] = done
                item["done_at"] = _now() if done else None
                self._save_project(project)
                self.write_checklist_file(project)
                return project
        raise WorkflowError(
            f"清单中没有编号 {item_id}（共 {len(project['checklist'])} 项）"
        )

    def write_checklist_file(self, project: dict[str, Any]) -> Path:
        lines = [f"# 文案审核清单 — {project['name']}", ""]
        for item in project["checklist"]:
            mark = "x" if item["done"] else " "
            lines.append(f"- [{mark}] {item['id']}. {item['text']}")
        lines.append("")
        path = self._project_dir(project["slug"]) / "checklist.md"
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    # ---------- reporting ----------
    @staticmethod
    def progress_percent(project: dict[str, Any]) -> int:
        """Stage progress: first stage = 0%, final stage （发布） = 100%."""
        idx = STAGES.index(project["stage"])
        return round(idx / (len(STAGES) - 1) * 100)

    def report_markdown(self, slug: str) -> str:
        project = self.get_project(slug)
        pct = self.progress_percent(project)
        done_items = sum(1 for i in project["checklist"] if i["done"])
        lines = [
            f"# 项目进度报告 — {project['name']}",
            "",
            f"- Slug: `{project['slug']}`",
            f"- 描述: {project['description'] or '（无）'}",
            f"- 当前阶段: **{project['stage']}**（{STAGES.index(project['stage']) + 1}/{len(STAGES)}，进度 {pct}%）",
            f"- 创建时间: {project['created_at']}",
            f"- 最近更新: {project['updated_at']}",
            f"- 审核清单: {done_items}/{len(project['checklist'])} 已完成",
            "",
            "## 阶段流转记录",
            "",
        ]
        for h in project["history"]:
            src = h["from"] or "（创建）"
            note = f" — {h['note']}" if h.get("note") else ""
            lines.append(f"- {h['at']}：{src} → {h['to']}{note}")
        lines += ["", "## 素材与文案版本", ""]
        for kind, (label, _sub) in ARTIFACT_KINDS.items():
            versions = project["artifacts"][kind]
            if not versions:
                lines.append(f"- {label}：暂无")
            for v in versions:
                note = f"（{v['note']}）" if v.get("note") else ""
                lines.append(
                    f"- {label} v{v['version']}：`{v['path']}`{note} [{v['added_at']}]"
                )
        lines += ["", "## 审核记录", ""]
        if project["reviews"]:
            for r in project["reviews"]:
                who = f"（{r['reviewer']}）" if r.get("reviewer") else ""
                lines.append(f"- [{r['at']}] [{r['stage']}]{who} {r['text']}")
        else:
            lines.append("- 暂无")
        lines += ["", "## 备注", ""]
        if project["notes"]:
            for n in project["notes"]:
                lines.append(f"- [{n['at']}] {n['text']}")
        else:
            lines.append("- 暂无")
        lines += ["", "## 文案审核清单", ""]
        for item in project["checklist"]:
            mark = "x" if item["done"] else " "
            lines.append(f"- [{mark}] {item['id']}. {item['text']}")
        lines.append("")
        return "\n".join(lines)

    def summary_line(self, project: dict[str, Any]) -> str:
        pct = self.progress_percent(project)
        bar_len = 20
        filled = round(pct / 100 * bar_len)
        bar = "█" * filled + "░" * (bar_len - filled)
        return (
            f"{project['slug']:<24} {project['name']}  "
            f"[{bar}] {pct:>3}%  阶段: {project['stage']}"
        )
