import subprocess

import pytest

from shipfast_mcp import project as proj


def test_status_fresh_project(project):
    s = proj.status(str(project))
    assert s["shipfast_installed"] == s["shipfast_available"]
    assert s["open_waves"][0]["wave"] == "W01"
    assert "W01-01" in s["open_waves"][0]["issues_waiting_po"]


def test_status_without_scaffold(tmp_path):
    assert "init" in proj.status(str(tmp_path))["hint"]


def test_next_code_global_and_wave(project):
    assert proj.next_code(str(project), "QT")["code"] == "QT-002"
    assert proj.next_code(str(project), "BL")["code"] == "BL-001"
    assert proj.next_code(str(project), "W")["code"] == "W02"
    assert proj.next_code(str(project), "ISSUE", "W01")["code"] == "W01-10"
    assert proj.next_code(str(project), "CR", "1")["code"] == "CR-W01-01"
    assert proj.next_code(str(project), "QA", "W01")["code"] == "QA01-1"
    with pytest.raises(ValueError):
        proj.next_code(str(project), "P")


def test_open_wave(project):
    r = proj.open_wave(str(project), "Đăng nhập", "Người dùng đăng nhập được", mode="direct")
    assert r["wave"] == "W02"
    readme = (project / "docs/04_waves/W02/README.md").read_text()
    assert "Đăng nhập" in readme and "Chốt thẳng" in readme and "Wxx" not in readme
    assert not (project / "docs/04_waves/W02/debate").exists()
    assert "| W02 |" in (project / "docs/04_waves/WAVES.md").read_text()
    assert proj.check(str(project))["ok"]


def test_open_wave_delegated_has_debate(project):
    r = proj.open_wave(str(project), "Lớn", "Mục tiêu", mode="delegated")
    assert (project / f"docs/04_waves/{r['wave']}/debate/r1-_mau.md").exists()


def test_new_decision(project):
    r = proj.new_decision(str(project), "KT", "Chọn stack", "Stack Choice", decision="Dùng X.", status="Hiệu lực")
    assert r["code"] == "KT-001"
    text = (project / r["file"]).read_text()
    assert "Chọn stack" in text and "Dùng X." in text and "| Trạng thái | Hiệu lực |" in text
    assert "[KT-001](KT-001-stack-choice.md)" in (project / "docs/05_decisions/README.md").read_text()
    assert proj.new_decision(str(project), "KT", "Khác", "other")["code"] == "KT-002"
    assert proj.status(str(project))["decisions_assumed"] == ["[KT-002](KT-002-other.md)"]


def test_check_detects_problems(project):
    (project / "docs/01_design/README.md").write_text("[gãy](khong-co.md) {{SLUG}}\n")
    (project / "docs/05_decisions/SP-009-orphan.md").write_text("# SP-009\n")
    readme = project / "docs/04_waves/W01/README.md"
    readme.write_text(readme.read_text().replace("🗣️ Discussion", "🚀 Closed"))
    issues = proj.check(str(project))["issues"]
    assert issues["link_gay"] and issues["bien_khung_con_sot"]
    assert issues["quyet_dinh_thieu_muc_luc"] == ["SP-009"]
    assert "W01" in issues["dong_wave_thieu_rut_kinh_nghiem"]
    assert issues["dong_wave_con_cho"]


def test_reads_labels_from_0_1(project):
    """Dự án dựng bằng 0.1.x giữ nhãn tiếng Việt trong file dữ liệu; status và check vẫn đọc đúng."""
    waves = project / "docs/04_waves/WAVES.md"
    waves.write_text(waves.read_text().replace("| Wave |", "| Đợt |").replace("🗣️ Discussion", "🗣️ Thảo luận"))
    readme = project / "docs/04_waves/W01/README.md"
    readme.write_text(readme.read_text().replace("🗣️ Discussion", "🗣️ Thảo luận"))
    s = proj.status(str(project))
    assert s["waves"][0]["wave"] == "W01"
    assert proj.check(str(project))["ok"]
    assert proj.open_wave(str(project), "Tiếp", "Mục tiêu")["wave"] == "W02"
    assert "| W02 |" in waves.read_text()
    readme.write_text(readme.read_text().replace("🗣️ Thảo luận", "🚀 Đã đóng"))
    assert "W01" in proj.check(str(project))["issues"]["dong_wave_thieu_rut_kinh_nghiem"]


def test_create_department(project):
    r = proj.create_department(str(project), "platform", "Nền tảng", "Code, dữ liệu, triển khai", "`src/`, `tests/`", "QT-002")
    assert r["department"] == "PLATFORM"
    agent = (project / ".claude/agents/dept-platform.md").read_text()
    assert agent.startswith("---\nname: dept-platform\nmodel: inherit\n") and "`src/`, `tests/`" in agent and "{{" not in agent
    assert "30 dòng" in agent
    readme = (project / "docs/departments/platform/README.md").read_text()
    assert "theo `QT-002`" in readme
    org = (project / "docs/ORGANIZATION.md").read_text()
    assert "| Nền tảng | PLATFORM |" in org and "| Nền tảng (PLATFORM) | `src/`, `tests/` |" in org
    assert proj.check(str(project))["ok"]
    r2 = proj.create_department(str(project), "QA", "Kiểm định", "Kiểm thử", "`tests/e2e/`", model="sonnet")
    assert "model: sonnet\n" in (project / ".claude/agents/dept-qa.md").read_text()
    assert "session_hint" in proj.status(str(project))
    with pytest.raises(ValueError, match="đã có"):
        proj.create_department(str(project), "PLATFORM", "x", "y", "z")
    with pytest.raises(ValueError):
        proj.create_department(str(project), "x", "x", "y", "z")


def test_refresh_departments(project):
    proj.create_department(str(project), "PLATFORM", "Nền tảng", "Code, dữ liệu", "`src/`, `tests/`", model="sonnet")
    agent = project / ".claude/agents/dept-platform.md"
    old = agent.read_text()
    agent.write_text(old.replace("## Ngân sách ngữ cảnh", "## Mục cũ"))
    custom = project / ".claude/agents/dept-legacy.md"
    custom.write_text("---\nname: dept-legacy\n---\nTự viết.\n")
    r = proj.refresh_departments(str(project))
    assert r["updated"] == [".claude/agents/dept-platform.md"] and "## Mục cũ" in agent.read_text()
    assert r["skipped"] and "dept-legacy" in r["skipped"][0]
    proj.refresh_departments(str(project), dry_run=False)
    assert agent.read_text() == old
    assert proj.refresh_departments(str(project))["unchanged"] == [".claude/agents/dept-platform.md"]


def test_department_effort_and_discipline(project):
    proj.create_department(
        str(project), "BUILD", "Thi công", "Code", "`src/`",
        model="sonnet", effort="Medium", discipline="Chạy test của module trước khi báo xong\n- Không đổi API công khai",
    )
    agent = project / ".claude/agents/dept-build.md"
    text = agent.read_text()
    assert text.startswith("---\nname: dept-build\nmodel: sonnet\neffort: medium\ndescription:")
    assert "- Chạy test của module trước khi báo xong\n- Không đổi API công khai\n\n## Ngân sách" in text
    agent.write_text(text.replace("## Báo cáo", "## Mục cũ"))
    proj.refresh_departments(str(project), dry_run=False)
    assert agent.read_text() == text

    proj.create_department(str(project), "DOCS", "Tài liệu", "Tài liệu", "`docs/`")
    docs = (project / ".claude/agents/dept-docs.md").read_text()
    assert "effort:" not in docs and proj.DEFAULT_DISCIPLINE in docs and "{{" not in docs
    with pytest.raises(ValueError, match="effort"):
        proj.create_department(str(project), "QA", "Kiểm định", "Kiểm thử", "`tests/`", effort="ultra")


def test_refresh_department_from_older_template(project):
    proj.create_department(str(project), "PLATFORM", "Nền tảng", "Code", "`src/`")
    agent = project / ".claude/agents/dept-platform.md"
    current = agent.read_text()
    start = current.index("## Kỷ luật riêng của bộ phận")
    agent.write_text(current[:start] + current[current.index("## Ngân sách ngữ cảnh"):])
    proj.refresh_departments(str(project), dry_run=False)
    assert agent.read_text() == current


def _set_state(project, state, wave="W01"):
    """Đổi trạng thái của một wave ở cả README và bảng wave."""
    for rel in (f"docs/04_waves/{wave}/README.md", "docs/04_waves/WAVES.md"):
        path = project / rel
        path.write_text(path.read_text().replace("🗣️ Discussion |", f"{state} |"))


@pytest.mark.parametrize(
    ("label", "key"),
    [
        ("✅ Đóng ([Build](https://example.com))", "Closed"),
        ("🚀 Closed (PO chốt đóng 2026-10-17)", "Closed"),
        ("🚀 Đã đóng", "Closed"),
        ("🔨 Build phần 1 (Đóng băng giao diện)", "Build"),
        ("🗣️ Discussion; W05-13 🔨 Build lô 1", "Discussion"),
        ("Chờ đóng", "Chờ đóng"),
    ],
)
def test_state_key_uses_leading_label(label, key):
    assert proj._state_key(label) == key


def test_closed_label_dong(project):
    _set_state(project, "✅ Đóng")
    assert proj.status(str(project))["open_waves"] == []
    issues = proj.check(str(project))["issues"]
    assert "trang_thai_khong_ro" not in issues and "trang_thai_lech" not in issues
    assert issues["dong_wave_thieu_rut_kinh_nghiem"] == ["W01"]


def test_check_reports_unknown_state(project):
    _set_state(project, "🎉 Hoàn thành")
    assert proj.check(str(project))["issues"]["trang_thai_khong_ro"] == [
        "W01: README «🎉 Hoàn thành» / WAVES.md «🎉 Hoàn thành»"
    ]


def test_check_closed_wave_missing_files(project):
    _set_state(project, "🚀 Closed")
    wave = project / "docs/04_waves/W01"
    (wave / "README.md").unlink()
    assert proj.check(str(project))["issues"]["wave_thieu_file"] == [
        "W01: README.md, 2-scope.md, 3-build.md, 4-cleanup.md, 5-acceptance.md"
    ]
    assert proj.status(str(project))["open_waves"] == []


def test_direct_wave_does_not_need_cleanup(project):
    readme = project / "docs/04_waves/W01/README.md"
    readme.write_text(readme.read_text().replace("| PO chốt |", "| Chốt thẳng (nhỏ) |"))
    _set_state(project, "🚀 Closed")
    assert proj.check(str(project))["issues"]["wave_thieu_file"] == ["W01: 2-scope.md, 3-build.md, 5-acceptance.md"]


def test_check_duplicate_codes(project):
    waves = project / "docs/04_waves/WAVES.md"
    waves.write_text(waves.read_text() + "| PO-01 | 2026-10-21 | A | — | — |\n| PO-01 | 2026-10-22 | B | — | — |\n")
    backlog = project / "docs/04_waves/BACKLOG.md"
    backlog.write_text(
        backlog.read_text() + "| BL-001 | A | — | — |\n\n| Mã cũ | Việc | Mã mới |\n|---|---|---|\n| BL-001 | A | BL-002 |\n"
    )
    decisions = project / "docs/05_decisions"
    (decisions / "SP-001-a.md").write_text("# SP-001\n")
    (decisions / "SP-001-b.md").write_text("# SP-001\n")
    assert proj.check(str(project))["issues"]["trung_ma"] == [
        "PO-01: 2 dòng trong docs/04_waves/WAVES.md",
        "SP-001: 2 file trong docs/05_decisions/",
    ]


def _git(root, *args):
    subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True
    )


def test_next_code_sees_other_branches_and_worktrees(project, tmp_path_factory):
    waves = project / "docs/04_waves/WAVES.md"
    _git(project, "init", "-b", "main")
    _git(project, "add", "-A")
    _git(project, "commit", "-m", "khung")
    _git(project, "checkout", "-b", "khac")
    waves.write_text(waves.read_text() + "| PO-07 | 2026-10-21 | A | — | — |\n")
    proj.new_decision(str(project), "KT", "A", "a")
    _git(project, "add", "-A")
    _git(project, "commit", "-m", "nhanh khac")
    _git(project, "checkout", "main")
    assert "PO-07" not in waves.read_text()
    assert proj.next_code(str(project), "PO")["code"] == "PO-08"
    assert proj.next_code(str(project), "KT")["code"] == "KT-002"

    other = tmp_path_factory.mktemp("wt") / "wt"
    _git(project, "worktree", "add", str(other), "-b", "wt")
    proj.open_wave(str(other), "Song song", "Mục tiêu")
    assert proj.next_code(str(project), "W")["code"] == "W03"


def test_accept_known_issues_hides_old_only(project):
    _set_state(project, "🚀 Closed")
    before = proj.check(str(project))["issues"]
    assert proj.accept_known_issues(str(project), "hồ sơ cũ")["accepted"] == before
    assert not proj.check(str(project))["ok"]
    pending = project / ".shipfast/pending/CLAUDE.md"
    pending.parent.mkdir()
    pending.write_text("x")
    report = proj.accept_known_issues(str(project), "hồ sơ cũ", dry_run=False)
    assert report["excluded"] == {"xung_dot_nang_cap": ["CLAUDE.md"]}
    (project / "docs/05_decisions/SP-009-orphan.md").write_text("# SP-009\n")
    result = proj.check(str(project))
    assert result["issues"] == {"quyet_dinh_thieu_muc_luc": ["SP-009"], "xung_dot_nang_cap": ["CLAUDE.md"]}
    assert result["known"]["wave_thieu_file"] == 1
    with pytest.raises(ValueError, match="reason"):
        proj.accept_known_issues(str(project), " ")
