"""Smoke tests for settings loading."""

from academic_research_agent.config import Settings, get_settings


def test_settings_defaults() -> None:
    settings = Settings(
        _env_file=None,  # ignore local .env in tests
    )
    assert settings.sqlite_path.endswith(".sqlite")
    assert settings.max_steps >= 1
    assert settings.openalex_mailto
    assert settings.crossref_mailto


def test_get_settings_cached() -> None:
    get_settings.cache_clear()
    a = get_settings()
    b = get_settings()
    assert a is b
