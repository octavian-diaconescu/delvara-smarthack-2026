"""NFR-01: the secret scanner works, and the repository contains no secrets.

Fake secrets are assembled at run time so this file never contains one itself.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "check_secrets.py"
_spec = importlib.util.spec_from_file_location("check_secrets", SCRIPT)
check_secrets = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_secrets)

FAKE = {
    "google_aq": "AQ." + "Ab" + "x1Y2" * 10,
    "google_aiza": "AI" + "za" + "Sy" + "A1b2C3d4" * 4 + "x",
    "anthropic": "sk-" + "ant-" + "api03-" + "a1B2" * 10,
    "openai": "sk-" + "proj-" + "a1B2" * 10,
    "github": "gh" + "p_" + "a1B2" * 9,
    "aws": "AK" + "IA" + "ABCDEFGH12345678",
    "pem": "-----BEGIN " + "RSA PRIVATE KEY-----",
}


@pytest.mark.parametrize("kind", sorted(FAKE))
def test_known_secret_formats_are_caught(kind):
    assert check_secrets.scan_text("f.py", f"x = '{FAKE[kind]}'\n", [])


def test_hard_coded_credential_assignment_is_caught():
    line = "DELVARA_LLM_API_KEY=" + "q9W8e7R6t5Y4u3I2o1P0" + "\n"
    assert check_secrets.scan_text("config.py", line, [])


def test_values_from_local_env_are_caught_in_any_format(tmp_path):
    env = tmp_path / ".env"
    value = "plainword" + "-not-a-known-format"
    env.write_text(f"DELVARA_LLM_API_KEY={value}\nAPI_PORT=8000\n", encoding="utf-8")
    values = check_secrets.local_env_secrets(env)
    assert values == [value]  # API_PORT is not a secret
    assert check_secrets.scan_text("notes.md", f"key is {value}\n", values)


def test_findings_never_echo_the_secret():
    problems = check_secrets.scan_text("f.py", FAKE["google_aq"] + "\n", [FAKE["google_aq"]])
    assert problems and all(FAKE["google_aq"] not in p for p in problems)


@pytest.mark.parametrize(
    "name", [".env", "backend/.env", ".env.local", "id_rsa", "certs/server.pem", "a/b.key"]
)
def test_secret_files_are_refused_by_name(name):
    assert check_secrets.scan_name(name)


@pytest.mark.parametrize("name", [".env.example", "backend/delvara/models.py", "README.md"])
def test_ordinary_files_pass_the_name_check(name):
    assert not check_secrets.scan_name(name)


def test_placeholders_and_code_are_not_flagged():
    text = (
        "DELVARA_LLM_API_KEY=\n"
        "api_key = os.environ.get('DELVARA_LLM_API_KEY')\n"
        "token: str | None = None\n"
        "password_hint = 'see the team vault'\n"
    )
    assert check_secrets.scan_text("x.py", text, []) == []


def test_allow_pragma_skips_a_documented_fake():
    line = f"example = '{FAKE['openai']}'  # secretscan: allow\n"
    assert check_secrets.scan_text("docs.md", line, []) == []


def test_repository_contains_no_secrets():
    """Every tracked file (or every file on disk when git is unavailable, as in CI)."""
    env_values = check_secrets.local_env_secrets(check_secrets.ROOT / ".env")
    problems = [
        p
        for name, data in check_secrets.all_files()
        for p in check_secrets.scan_blob(name, data, env_values)
    ]
    assert problems == []
