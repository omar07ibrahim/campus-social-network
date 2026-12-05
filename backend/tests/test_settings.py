"""JWT secret handling: tokens must stay valid when the backend restarts."""

from app.settings import Settings, get_settings, load_or_create_secret


def test_generated_secret_is_stored_and_reused(tmp_path):
    path = tmp_path / ".jwt_secret"
    first = load_or_create_secret(path)
    assert len(first) >= 32
    assert path.stat().st_mode & 0o777 == 0o600
    # A "restart" reads the same secret back instead of generating a new one.
    assert load_or_create_secret(path) == first


def test_empty_secret_file_is_replaced(tmp_path):
    path = tmp_path / ".jwt_secret"
    path.write_text("\n")
    assert load_or_create_secret(path).strip()


def test_token_survives_a_restart(tmp_path, monkeypatch):
    from app.security import create_access_token, decode_access_token

    monkeypatch.setenv("JWT_SECRET", "")
    monkeypatch.setenv("JWT_SECRET_FILE", str(tmp_path / ".jwt_secret"))
    get_settings.cache_clear()
    try:
        token = create_access_token(7)
        get_settings.cache_clear()  # a new process builds its settings again
        assert decode_access_token(token) == 7
    finally:
        get_settings.cache_clear()


def test_explicit_secret_wins(tmp_path):
    settings = Settings(jwt_secret="from-env", jwt_secret_file=str(tmp_path / "unused"))
    assert settings.jwt_secret == "from-env"
    assert not (tmp_path / "unused").exists()
