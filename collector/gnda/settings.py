"""Runtime settings loaded from the environment, with guards that keep tests off production."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import urlsplit, urlunsplit

ENVIRONMENTS = ("development", "test", "production")
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


class SettingsError(ValueError):
    """Raised when the environment is missing or unsafe."""


def redact_dsn(dsn: str) -> str:
    """Return the DSN with any password replaced by ***."""
    parts = urlsplit(dsn)
    if parts.password is None:
        return dsn
    netloc = parts.netloc.replace(f":{parts.password}@", ":***@", 1)
    return urlunsplit(parts._replace(netloc=netloc))


@dataclass(frozen=True)
class Settings:
    env: str
    database_url: str = field(repr=False)

    @property
    def database_url_redacted(self) -> str:
        return redact_dsn(self.database_url)

    def __str__(self) -> str:
        return f"Settings(env={self.env!r}, database_url={self.database_url_redacted!r})"


def load_settings(environ: Mapping[str, str]) -> Settings:
    env = environ.get("GNDA_ENV", "development")
    if env not in ENVIRONMENTS:
        raise SettingsError(f"GNDA_ENV must be one of {', '.join(ENVIRONMENTS)}")
    database_url = environ.get("GNDA_DATABASE_URL", "").strip()
    if not database_url:
        raise SettingsError("GNDA_DATABASE_URL is required")
    host = (urlsplit(database_url).hostname or "").lower()
    if env == "test" and host not in LOCAL_HOSTS:
        raise SettingsError("test environment must use a local database")
    production_host = environ.get("GNDA_PRODUCTION_DB_HOST", "").strip().lower()
    if env != "production" and production_host and host == production_host:
        raise SettingsError("only the production environment may use the production database")
    return Settings(env=env, database_url=database_url)
