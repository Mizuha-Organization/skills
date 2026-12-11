import zipfile
from pathlib import Path

import pytest

from scripts.package_skill import package_skill, should_exclude


@pytest.mark.parametrize(
    "path,expected",
    [
        ("my-skill/SKILL.md", False),
        ("my-skill/scripts/run.py", False),
        ("my-skill/__pycache__/x.cpython-311.pyc", True),
        ("my-skill/scripts/__pycache__/x.py", True),
        ("my-skill/node_modules/pkg/index.js", True),
        ("my-skill/mod.pyc", True),
        ("my-skill/.DS_Store", True),
        ("my-skill/assets/.DS_Store", True),
        # evals is excluded only at the skill root
        ("my-skill/evals/evals.json", True),
        ("my-skill/references/evals/notes.md", False),
        # tests is likewise excluded only at the skill root
        ("my-skill/tests/test_x.py", True),
        ("my-skill/scripts/tests/helper.py", False),
    ],
)
def test_should_exclude(path, expected):
    assert should_exclude(Path(path)) is expected


@pytest.fixture
def skill(tmp_path):
    d = tmp_path / "src" / "demo-skill"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("---\nname: demo-skill\ndescription: Demo.\n---\nHi\n")
    (d / "scripts").mkdir()
    (d / "scripts" / "run.py").write_text("print(1)\n")
    (d / "evals").mkdir()
    (d / "evals" / "evals.json").write_text("{}")
    (d / "tests").mkdir()
    (d / "tests" / "test_run.py").write_text("def test_x(): pass\n")
    (d / "__pycache__").mkdir()
    (d / "__pycache__" / "run.pyc").write_bytes(b"x")
    (d / ".DS_Store").write_bytes(b"x")
    return d


def test_packages_and_excludes_artifacts(skill, tmp_path):
    out = tmp_path / "dist"
    result = package_skill(skill, out)
    assert result == out.resolve() / "demo-skill.skill"
    with zipfile.ZipFile(result) as z:
        assert sorted(z.namelist()) == ["demo-skill/SKILL.md", "demo-skill/scripts/run.py"]


def test_defaults_output_to_cwd(skill, tmp_path, monkeypatch):
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    result = package_skill(skill)
    assert result == cwd.resolve() / "demo-skill.skill"
    assert result.exists()


def test_missing_folder(tmp_path, capsys):
    assert package_skill(tmp_path / "nope") is None
    assert "Skill folder not found" in capsys.readouterr().out


def test_path_is_not_a_directory(tmp_path, capsys):
    f = tmp_path / "file.txt"
    f.write_text("x")
    assert package_skill(f) is None
    assert "not a directory" in capsys.readouterr().out


def test_missing_skill_md(tmp_path, capsys):
    d = tmp_path / "empty-skill"
    d.mkdir()
    assert package_skill(d) is None
    assert "SKILL.md not found" in capsys.readouterr().out


def test_invalid_skill_is_not_packaged(tmp_path, capsys):
    d = tmp_path / "bad"
    d.mkdir()
    (d / "SKILL.md").write_text("---\nname: Bad_Name\ndescription: d\n---\n")
    out = tmp_path / "dist"
    assert package_skill(d, out) is None
    assert "Validation failed" in capsys.readouterr().out
    assert not list(out.glob("*.skill")) if out.exists() else True
