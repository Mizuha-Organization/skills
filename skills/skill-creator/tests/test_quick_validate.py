import pytest

from scripts.quick_validate import validate_skill


def write_skill(tmp_path, frontmatter: str, body: str = "# Body\n"):
    (tmp_path / "SKILL.md").write_text(f"---\n{frontmatter}\n---\n{body}")
    return tmp_path


def test_valid_skill(tmp_path):
    write_skill(tmp_path, "name: my-skill\ndescription: Does a thing.")
    assert validate_skill(tmp_path) == (True, "Skill is valid!")


def test_accepts_all_allowed_optional_keys(tmp_path):
    write_skill(
        tmp_path,
        "name: my-skill\ndescription: Does a thing.\nlicense: MIT\n"
        "allowed-tools: Read\nmetadata:\n  author: me\ncompatibility: needs python",
    )
    assert validate_skill(tmp_path)[0] is True


def test_missing_skill_md(tmp_path):
    assert validate_skill(tmp_path) == (False, "SKILL.md not found")


def test_no_frontmatter(tmp_path):
    (tmp_path / "SKILL.md").write_text("# Just markdown\n")
    assert validate_skill(tmp_path) == (False, "No YAML frontmatter found")


def test_unterminated_frontmatter(tmp_path):
    (tmp_path / "SKILL.md").write_text("---\nname: x\ndescription: y\n")
    assert validate_skill(tmp_path) == (False, "Invalid frontmatter format")


def test_invalid_yaml(tmp_path):
    write_skill(tmp_path, "name: [unclosed\ndescription: y")
    ok, msg = validate_skill(tmp_path)
    assert not ok and msg.startswith("Invalid YAML in frontmatter")


def test_frontmatter_not_a_dict(tmp_path):
    write_skill(tmp_path, "- a\n- b")
    assert validate_skill(tmp_path) == (False, "Frontmatter must be a YAML dictionary")


def test_unexpected_keys_are_listed_sorted(tmp_path):
    write_skill(tmp_path, "name: a\ndescription: d\nzeta: 1\nalpha: 2")
    ok, msg = validate_skill(tmp_path)
    assert not ok
    assert "Unexpected key(s) in SKILL.md frontmatter: alpha, zeta" in msg


def test_missing_name(tmp_path):
    write_skill(tmp_path, "description: d")
    assert validate_skill(tmp_path) == (False, "Missing 'name' in frontmatter")


def test_missing_description(tmp_path):
    write_skill(tmp_path, "name: a")
    assert validate_skill(tmp_path) == (False, "Missing 'description' in frontmatter")


def test_non_string_name(tmp_path):
    write_skill(tmp_path, "name: 123\ndescription: d")
    assert validate_skill(tmp_path) == (False, "Name must be a string, got int")


@pytest.mark.parametrize("name", ["My-Skill", "my_skill", "my skill", "skill!"])
def test_name_must_be_kebab_case(tmp_path, name):
    write_skill(tmp_path, f"name: '{name}'\ndescription: d")
    ok, msg = validate_skill(tmp_path)
    assert not ok and "should be kebab-case" in msg


@pytest.mark.parametrize("name", ["-skill", "skill-", "my--skill"])
def test_name_hyphen_rules(tmp_path, name):
    write_skill(tmp_path, f"name: {name}\ndescription: d")
    ok, msg = validate_skill(tmp_path)
    assert not ok and "cannot start/end with hyphen or contain consecutive hyphens" in msg


def test_name_length_boundary(tmp_path):
    write_skill(tmp_path, f"name: {'a' * 64}\ndescription: d")
    assert validate_skill(tmp_path)[0] is True
    write_skill(tmp_path, f"name: {'a' * 65}\ndescription: d")
    ok, msg = validate_skill(tmp_path)
    assert not ok and "Name is too long (65 characters)" in msg


def test_non_string_description(tmp_path):
    write_skill(tmp_path, "name: a\ndescription: [x]")
    assert validate_skill(tmp_path) == (False, "Description must be a string, got list")


@pytest.mark.parametrize("desc", ["use <b> here", "a > b"])
def test_description_rejects_angle_brackets(tmp_path, desc):
    write_skill(tmp_path, f"name: a\ndescription: '{desc}'")
    assert validate_skill(tmp_path) == (False, "Description cannot contain angle brackets (< or >)")


def test_description_length_boundary(tmp_path):
    write_skill(tmp_path, f"name: a\ndescription: {'d' * 1024}")
    assert validate_skill(tmp_path)[0] is True
    write_skill(tmp_path, f"name: a\ndescription: {'d' * 1025}")
    ok, msg = validate_skill(tmp_path)
    assert not ok and "Description is too long (1025 characters)" in msg


def test_compatibility_validation(tmp_path):
    write_skill(tmp_path, "name: a\ndescription: d\ncompatibility: [x]")
    assert validate_skill(tmp_path) == (False, "Compatibility must be a string, got list")
    write_skill(tmp_path, f"name: a\ndescription: d\ncompatibility: {'c' * 501}")
    ok, msg = validate_skill(tmp_path)
    assert not ok and "Compatibility is too long (501 characters)" in msg
    write_skill(tmp_path, f"name: a\ndescription: d\ncompatibility: {'c' * 500}")
    assert validate_skill(tmp_path)[0] is True


def test_accepts_string_path(tmp_path):
    write_skill(tmp_path, "name: a\ndescription: d")
    assert validate_skill(str(tmp_path))[0] is True
