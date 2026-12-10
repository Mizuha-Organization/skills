import pytest

from scripts.utils import parse_skill_md


def make(tmp_path, text):
    (tmp_path / "SKILL.md").write_text(text)
    return tmp_path


def test_simple_fields(tmp_path):
    text = "---\nname: my-skill\ndescription: Does things\n---\nBody\n"
    name, desc, content = parse_skill_md(make(tmp_path, text))
    assert (name, desc, content) == ("my-skill", "Does things", text)


def test_strips_quotes(tmp_path):
    text = "---\nname: \"my-skill\"\ndescription: 'Quoted desc'\n---\n"
    name, desc, _ = parse_skill_md(make(tmp_path, text))
    assert (name, desc) == ("my-skill", "Quoted desc")


@pytest.mark.parametrize("indicator", [">", "|", ">-", "|-"])
def test_multiline_description_is_joined(tmp_path, indicator):
    text = f"---\nname: s\ndescription: {indicator}\n  first line\n  second line\nlicense: MIT\n---\n"
    name, desc, _ = parse_skill_md(make(tmp_path, text))
    assert name == "s"
    assert desc == "first line second line"


def test_multiline_description_with_tab_indent(tmp_path):
    text = "---\nname: s\ndescription: >\n\tone\n\ttwo\n---\n"
    assert parse_skill_md(make(tmp_path, text))[1] == "one two"


def test_field_after_multiline_description_is_still_parsed(tmp_path):
    text = "---\ndescription: >\n  abc\nname: later\n---\n"
    name, desc, _ = parse_skill_md(make(tmp_path, text))
    assert (name, desc) == ("later", "abc")


def test_missing_fields_default_to_empty(tmp_path):
    name, desc, _ = parse_skill_md(make(tmp_path, "---\nlicense: MIT\n---\n"))
    assert (name, desc) == ("", "")


def test_missing_opening_delimiter(tmp_path):
    with pytest.raises(ValueError, match="no opening ---"):
        parse_skill_md(make(tmp_path, "name: x\n"))


def test_missing_closing_delimiter(tmp_path):
    with pytest.raises(ValueError, match="no closing ---"):
        parse_skill_md(make(tmp_path, "---\nname: x\n"))
