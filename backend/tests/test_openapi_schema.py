from app.cli.export_openapi import SCHEMA_PATH, render
from app.main import app


def test_committed_schema_is_current() -> None:
    # The frontend client is generated from openapi.json; regenerate with
    # `python -m app.cli.export_openapi` after changing any route or schema.
    assert SCHEMA_PATH.read_text(encoding="utf-8") == render()


def test_errors_are_documented_as_problem_json() -> None:
    schema = app.openapi()
    invite = schema["paths"]["/api/v1/admin/users"]["post"]["responses"]
    for status in ("401", "403", "409", "502", "503"):
        content = invite[status]["content"]["application/problem+json"]["schema"]
        assert content == {"$ref": "#/components/schemas/ProblemDetails"}
    assert set(schema["components"]["schemas"]["ProblemDetails"]["required"]) == {
        "type",
        "title",
        "status",
        "detail",
        "request_id",
    }
