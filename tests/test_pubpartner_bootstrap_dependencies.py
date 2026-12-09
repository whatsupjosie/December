from importlib.metadata import PackageNotFoundError

from scripts import bootstrap_dependencies


def test_requirement_versions_with_inline_comments_are_checked(tmp_path, monkeypatch):
    requirements = tmp_path / "requirements.txt"
    requirements.write_text(
        "# Standalone requirements\n"
        "pyjwt[crypto]>=2.10,<3  # Verify provider consent\n"
        "sse-starlette>=2,<3\t# Compatible with Reach's Starlette line\n"
        "legacy @ https://example.invalid/legacy.whl#sha256=abcdef\n",
        encoding="utf-8",
    )
    checked = []

    def version(name):
        checked.append(name)
        if name == "pyjwt":
            raise PackageNotFoundError(name)
        return "4.0"

    monkeypatch.setattr(bootstrap_dependencies.metadata, "version", version)
    problems = bootstrap_dependencies.requirement_problems(requirements)

    assert checked == ["pyjwt", "sse-starlette", "legacy"]
    assert problems == ["pyjwt: not installed", "sse-starlette: installed 4.0, requires <3,>=2"]
