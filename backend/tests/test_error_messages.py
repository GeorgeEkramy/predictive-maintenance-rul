"""Failures reach the person as sentences, with the parts needed to translate them."""

import ast
import json
from pathlib import Path

from app.api.messages import LABELS, SENTENCES, explain

ROOT = Path(__file__).parents[2]
ERRORS = [
    "AppError",
    "AuthenticationError",
    "PermissionDeniedError",
    "NotFoundError",
    "ConflictError",
    "InvalidInputError",
    "UnavailableError",
    "RateLimitedError",
    "UnreadableReport",
]


def sentences_in(source: Path) -> set[str]:
    """Every literal sentence given to one of the application's errors, or declared as its default."""
    found = set()
    for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ERRORS and node.args:
            value = node.args[0]
        elif isinstance(node, ast.ClassDef) and node.name in ERRORS:
            value = next(
                (n.value for n in node.body if isinstance(n, ast.Assign) and n.targets[0].id == "detail"),
                None,
            )
        else:
            continue
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            found.add(value.value)
    return found


def server_sentences() -> set[str]:
    sources = [*(ROOT / "backend/app").rglob("*.py"), ROOT / "ml/foresight_ml/disks/report.py"]
    sentences = set().union(*(sentences_in(path) for path in sources))
    return sentences | {sentence for sentence, _ in SENTENCES.values()} | set(LABELS.values())


def test_every_sentence_the_api_can_send_is_translated():
    sentences = server_sentences()
    french = json.loads((ROOT / "frontend/src/i18n/locales/fr.json").read_text(encoding="utf-8"))

    assert len(sentences) > 60
    assert sorted(sentences - set(french)) == []


def test_validation_problems_are_sentences_that_never_repeat_the_input():
    problem = explain(
        {
            "type": "string_too_short",
            "loc": ("body", "password"),
            "ctx": {"min_length": 12},
            "input": "hunter2",
        }
    )
    assert problem["detail"] == "Password is too short. It needs at least 12 characters."
    assert problem["values"] == {"field": "Password", "limit": 12}
    assert "hunter2" not in str(problem)


def test_errors_from_the_api_carry_a_message_to_translate(client):
    wrong = client.post("/api/v1/auth/login", json={"username": "nobody", "password": "wrong password"})
    assert wrong.json()["message"] == "The username or password is not correct."

    body = client.post("/api/v1/auth/login", json={"username": "a b", "password": ""}).json()
    assert body["detail"] == "Please check what you entered."
    assert {e["values"]["field"] for e in body["errors"]} == {"Username", "Password"}

    missing = client.get("/api/v1/nothing-here")
    assert missing.status_code == 404
    assert missing.json()["detail"].startswith("This function is not available.")
