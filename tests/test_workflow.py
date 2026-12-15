import json
import tempfile
import unittest
from pathlib import Path

from ai_creator_workflow import STAGES, WorkflowError, Workspace, slugify
from ai_creator_workflow.cli import main


class WorkspaceTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ws = Workspace(Path(self.tmp.name) / "ws")


class TestSlugify(unittest.TestCase):
    def test_ascii_name(self):
        self.assertEqual(slugify("My Video Project!"), "my-video-project")

    def test_chinese_name_falls_back_to_stable_hash(self):
        slug = slugify("剧情解说第一期")
        self.assertTrue(slug.startswith("project-"))
        self.assertEqual(slug, slugify("剧情解说第一期"))


class TestCreateProject(WorkspaceTestCase):
    def test_create_makes_dirs_index_and_json(self):
        project = self.ws.create_project("Demo Video", description="示例")
        self.assertEqual(project["slug"], "demo-video")
        self.assertEqual(project["stage"], STAGES[0])
        root = self.ws.root / "demo-video"
        for sub in ("materials", "drafts", "reviews", "revisions", "final"):
            self.assertTrue((root / sub).is_dir(), sub)
        self.assertTrue((root / "project.json").exists())
        self.assertTrue((root / "checklist.md").exists())
        index = json.loads((self.ws.root / "index.json").read_text(encoding="utf-8"))
        self.assertEqual([p["slug"] for p in index["projects"]], ["demo-video"])

    def test_duplicate_project_rejected(self):
        self.ws.create_project("Demo")
        with self.assertRaises(WorkflowError):
            self.ws.create_project("Demo")

    def test_unknown_project_raises(self):
        with self.assertRaises(WorkflowError):
            self.ws.get_project("nope")


class TestStages(WorkspaceTestCase):
    def test_advance_through_all_stages(self):
        self.ws.create_project("Demo")
        for expected in STAGES[1:]:
            project = self.ws.advance("demo")
            self.assertEqual(project["stage"], expected)
        self.assertEqual(Workspace.progress_percent(project), 100)
        with self.assertRaises(WorkflowError):
            self.ws.advance("demo")

    def test_history_is_logged_with_timestamps(self):
        self.ws.create_project("Demo")
        self.ws.advance("demo", note="原片看完")
        project = self.ws.get_project("demo")
        self.assertEqual(len(project["history"]), 2)
        self.assertEqual(project["history"][1]["from"], STAGES[0])
        self.assertEqual(project["history"][1]["to"], STAGES[1])
        self.assertEqual(project["history"][1]["note"], "原片看完")
        self.assertTrue(project["history"][1]["at"])

    def test_set_stage_and_invalid_stage(self):
        self.ws.create_project("Demo")
        project = self.ws.set_stage("demo", "文案修改")
        self.assertEqual(project["stage"], "文案修改")
        with self.assertRaises(WorkflowError):
            self.ws.set_stage("demo", "不存在的阶段")
        with self.assertRaises(WorkflowError):
            self.ws.set_stage("demo", "文案修改")  # already there


class TestNotesReviewsArtifacts(WorkspaceTestCase):
    def test_notes_and_reviews(self):
        self.ws.create_project("Demo")
        self.ws.add_note("demo", "注意片头节奏")
        self.ws.add_review("demo", "第 3 段剧情有误", reviewer="小王")
        project = self.ws.get_project("demo")
        self.assertEqual(project["notes"][0]["text"], "注意片头节奏")
        self.assertEqual(project["reviews"][0]["reviewer"], "小王")
        self.assertEqual(project["reviews"][0]["stage"], STAGES[0])

    def test_artifacts_versioned_and_chinese_alias(self):
        self.ws.create_project("Demo")
        e1 = self.ws.add_artifact("demo", "material", "materials/ep1.mp4")
        e2 = self.ws.add_artifact("demo", "原始素材", "materials/ep2.mp4")
        self.assertEqual((e1["version"], e2["version"]), (1, 2))
        d1 = self.ws.add_artifact("demo", "第一版文案", "drafts/v1.md")
        self.assertEqual(d1["version"], 1)
        project = self.ws.get_project("demo")
        self.assertEqual(len(project["artifacts"]["material"]), 2)
        self.assertEqual(len(project["artifacts"]["draft"]), 1)
        with self.assertRaises(WorkflowError):
            self.ws.add_artifact("demo", "bogus", "x.txt")


class TestChecklistAndReport(WorkspaceTestCase):
    def test_checklist_toggle_and_file(self):
        self.ws.create_project("Demo")
        project = self.ws.set_checklist_item("demo", 1, done=True)
        self.assertTrue(project["checklist"][0]["done"])
        self.assertTrue(project["checklist"][0]["done_at"])
        text = (self.ws.root / "demo" / "checklist.md").read_text(encoding="utf-8")
        self.assertIn("- [x] 1.", text)
        project = self.ws.set_checklist_item("demo", 1, done=False)
        self.assertFalse(project["checklist"][0]["done"])
        with self.assertRaises(WorkflowError):
            self.ws.set_checklist_item("demo", 999)

    def test_report_markdown_contents(self):
        self.ws.create_project("Demo", description="示例项目")
        self.ws.advance("demo")
        self.ws.add_artifact("demo", "draft", "drafts/v1.md", note="初稿")
        self.ws.add_note("demo", "一条备注")
        self.ws.add_review("demo", "逻辑没问题")
        self.ws.set_checklist_item("demo", 2, done=True)
        report = self.ws.report_markdown("demo")
        self.assertIn("项目进度报告 — Demo", report)
        self.assertIn("初稿制作", report)
        self.assertIn("drafts/v1.md", report)
        self.assertIn("一条备注", report)
        self.assertIn("逻辑没问题", report)
        self.assertIn("- [x] 2.", report)
        # Stage 2 of 8 -> 14%
        self.assertIn("14%", report)


class TestMultipleProjects(WorkspaceTestCase):
    def test_list_and_filter_by_stage(self):
        self.ws.create_project("Alpha")
        self.ws.create_project("Beta")
        self.ws.advance("beta")
        self.assertEqual(len(self.ws.list_projects()), 2)
        self.assertEqual(
            [p["slug"] for p in self.ws.list_projects(stage="原片学习")], ["alpha"]
        )
        self.assertEqual(
            [p["slug"] for p in self.ws.list_projects(stage="初稿制作")], ["beta"]
        )
        with self.assertRaises(WorkflowError):
            self.ws.list_projects(stage="乱写")


class TestCli(WorkspaceTestCase):
    def run_cli(self, *argv):
        return main(["--root", str(self.ws.root), *argv])

    def test_cli_end_to_end(self):
        self.assertEqual(self.run_cli("init"), 0)
        self.assertEqual(self.run_cli("new", "CLI Demo", "--description", "演示"), 0)
        self.assertEqual(self.run_cli("list"), 0)
        self.assertEqual(self.run_cli("list", "--stage", "原片学习"), 0)
        self.assertEqual(self.run_cli("advance", "cli-demo", "--note", "开工"), 0)
        self.assertEqual(self.run_cli("stage", "cli-demo", "剧情准确性审核"), 0)
        self.assertEqual(self.run_cli("note", "cli-demo", "备注", "一条"), 0)
        self.assertEqual(
            self.run_cli("review", "cli-demo", "剧情无误", "--reviewer", "小李"), 0
        )
        self.assertEqual(
            self.run_cli("artifact", "add", "cli-demo", "draft", "drafts/v1.md"), 0
        )
        self.assertEqual(self.run_cli("artifact", "list", "cli-demo"), 0)
        self.assertEqual(self.run_cli("checklist", "cli-demo", "--check", "1"), 0)
        self.assertEqual(self.run_cli("show", "cli-demo"), 0)
        out = Path(self.tmp.name) / "report.md"
        self.assertEqual(
            self.run_cli("report", "cli-demo", "--output", str(out)), 0
        )
        self.assertIn("CLI Demo", out.read_text(encoding="utf-8"))
        self.assertEqual(self.run_cli("report"), 0)

    def test_cli_error_returns_1(self):
        self.assertEqual(self.run_cli("show", "missing"), 1)
        self.assertEqual(self.run_cli("advance", "missing"), 1)


if __name__ == "__main__":
    unittest.main()
