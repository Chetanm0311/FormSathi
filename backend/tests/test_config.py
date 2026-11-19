"""CORS origins come from one comma separated setting."""

from app.core.config import Settings


def test_default_origins_are_the_local_dev_servers():
    assert Settings(_env_file=None).cors_origin_list == ["http://localhost:5173", "http://localhost:3000"]


def test_origins_are_split_trimmed_and_normalised():
    s = Settings(_env_file=None, cors_origins=" https://formsathi.vercel.app/ , ,http://localhost:5173 ")
    assert s.cors_origin_list == ["https://formsathi.vercel.app", "http://localhost:5173"]


def test_empty_setting_allows_no_origins():
    assert Settings(_env_file=None, cors_origins="").cors_origin_list == []
