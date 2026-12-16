"""Seam S1: gnda.settings.load_settings(environ). Tests must never reach production."""

import pytest

from gnda.settings import SettingsError, load_settings

LOCAL_DSN = "postgresql://gnda_collector:x@localhost:55432/gnda_test"


def test_test_environment_refuses_a_remote_database() -> None:
    environ = {
        "GNDA_ENV": "test",
        "GNDA_DATABASE_URL": "postgresql://gnda_collector:x@db.abcdefgh.supabase.co:5432/postgres",
    }
    with pytest.raises(SettingsError, match="test environment must use a local database"):
        load_settings(environ)


def test_non_production_environment_refuses_the_registered_production_host() -> None:
    environ = {
        "GNDA_ENV": "development",
        "GNDA_DATABASE_URL": "postgresql://gnda_collector:x@prod-db.example.org:5432/postgres",
        "GNDA_PRODUCTION_DB_HOST": "prod-db.example.org",
    }
    with pytest.raises(SettingsError, match="only the production environment may use"):
        load_settings(environ)


def test_database_url_is_required() -> None:
    with pytest.raises(SettingsError, match="GNDA_DATABASE_URL is required"):
        load_settings({"GNDA_ENV": "development"})


def test_unknown_environment_name_is_rejected() -> None:
    with pytest.raises(SettingsError, match="GNDA_ENV must be one of"):
        load_settings({"GNDA_ENV": "staging", "GNDA_DATABASE_URL": LOCAL_DSN})


def test_settings_never_reveal_the_database_password() -> None:
    settings = load_settings(
        {
            "GNDA_ENV": "development",
            "GNDA_DATABASE_URL": "postgresql://gnda_collector:s3cr3t-pw@localhost:5432/gnda_dev",
        }
    )
    assert "s3cr3t-pw" not in repr(settings)
    assert "s3cr3t-pw" not in str(settings)
    assert (
        settings.database_url_redacted == "postgresql://gnda_collector:***@localhost:5432/gnda_dev"
    )


def test_production_environment_may_use_the_registered_production_host() -> None:
    settings = load_settings(
        {
            "GNDA_ENV": "production",
            "GNDA_DATABASE_URL": "postgresql://gnda_collector:x@prod-db.example.org:5432/postgres",
            "GNDA_PRODUCTION_DB_HOST": "prod-db.example.org",
        }
    )
    assert settings.env == "production"


def test_a_database_url_without_password_is_shown_unchanged() -> None:
    dsn = "postgresql://gnda_collector@localhost:5432/gnda_dev"
    assert load_settings({"GNDA_DATABASE_URL": dsn}).database_url_redacted == dsn
