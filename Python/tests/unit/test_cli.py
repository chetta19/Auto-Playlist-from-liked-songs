from auto_playlist.cli import main


def test_help_does_not_load_secrets():
    assert main(["--help"]) == 0


def test_missing_config_fails_before_constructing_spotify(monkeypatch, caplog):
    monkeypatch.delenv("SPOTIFY_CLIENT_ID", raising=False)
    monkeypatch.delenv("SPOTIFY_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("SPOTIFY_REFRESH_TOKEN", raising=False)
    assert main([]) == 1
    assert "SPOTIFY_CLIENT_ID" in caplog.text
