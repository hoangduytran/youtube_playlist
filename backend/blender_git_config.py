"""Local config loader for the isolated find-replace product.

This module mirrors the repository-level config API but resolves paths from the
`find-replace/` product root so the product can run independently from the rest
of the repository.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, ClassVar, Dict, Mapping, Optional

from src.config.constants import (
    CONFIG_BOOL_DEFAULT_TEXT,
    CONFIG_FALSE_VALUES,
    CONFIG_FILENAME,
    CONFIG_KEY_HOME_DIRECTORY,
    CONFIG_KEY_OUTPUT_DIR,
    CONFIG_KEY_PATH,
    CONFIG_KEY_PLURAL_TEST_PO_PATH,
    CONFIG_KEY_TABLES,
    CONFIG_KEY_TEST_PO_PATH,
    CONFIG_METADATA_HOME_DIRECTORY,
    CONFIG_METADATA_CONFIG_PATH,
    CONFIG_METADATA_REPO_ROOT,
    CONFIG_SECTION_CHAT_DATABASE,
    CONFIG_SECTION_CONFIG,
    CONFIG_SECTION_DATABASE,
    CONFIG_SECTION_DICTIONARY_FILES,
    CONFIG_SECTION_PATHS,
    CONFIG_SECTION_PO_TABLES,
    CONFIG_SECTION_REVIEW,
    CONFIG_SECTION_SERVER,
    CONFIG_SECTION_TRANSLATION,
    CONFIG_TRUE_VALUES,
    DB_TABLE_SUGGESTIONS,
    DEFAULT_EMPTY_TEXT,
    DEFAULT_EXPORT_PATH,
    DEFAULT_FIND_REPLACE_HISTORY_DIR,
    DEFAULT_GOOGLE_HOST,
    DEFAULT_GOOGLE_PATH,
    DEFAULT_GOOGLE_PORT,
    DEFAULT_GOOGLE_SCHEME,
    DEFAULT_GOOGLE_TIMEOUT_SECONDS,
    DEFAULT_HOME_DIRECTORY,
    DEFAULT_LEGACY_CHAT_DATABASE_PATH,
    DEFAULT_LEGACY_CHATS_DIR,
    DEFAULT_LEGACY_PO_DIRECTORY,
    DEFAULT_LOGGING_CONFIG_PATH,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_PRODUCT_ROOT,
    DEFAULT_PROJECT_FILES_DIR,
    DEFAULT_REVIEW_AUTOSAVE_ENABLED,
    DEFAULT_REVIEW_AUTOSAVE_INTERVAL,
    DEFAULT_SERVER_HOST,
    DEFAULT_SERVER_PORT,
    DEFAULT_SERVER_URL,
    DEFAULT_SOURCE_LANGUAGE,
    DEFAULT_TARGET_LANGUAGE,
    DEFAULT_USE_RST_HANDLERS,
    PATH_KEY_CHATS_DIR,
    PATH_KEY_DEFAULT_PO_DIRECTORY,
    PATH_KEY_FIND_REPLACE_CACHE_DB_PATH,
    PATH_KEY_FIND_REPLACE_CHANGESETS_DB_PATH,
    PATH_KEY_FIND_REPLACE_DB_PATH,
    PATH_KEY_FIND_REPLACE_DIR,
    PATH_KEY_FIND_REPLACE_HISTORY_DIR,
    PATH_KEY_FIND_REPLACE_OUTPUT_DIR,
    PATH_KEY_LOGGING_CONFIG_PATH,
    PATH_KEY_OUTPUT_DIR,
    PATH_KEY_PO_DICTS_DB_PATH,
    PATH_KEY_PROJECT_FILES_DIR,
    PATH_KEY_REVIEW_SESSIONS_DB_PATH,
    REVIEW_KEY_AUTOSAVE_ENABLED,
    REVIEW_KEY_AUTOSAVE_INTERVAL,
    SERVER_KEY_FASTAPI_PORT,
    SERVER_KEY_FASTAPI_URL,
    SERVER_KEY_HOST,
    CHAT_DATABASE_KEY_MARKDOWN_DIR,
    TRANSLATION_KEY_DATABASE_PATH,
    TRANSLATION_KEY_EXPORT_PATH,
    TRANSLATION_KEY_GOOGLE_HOST,
    TRANSLATION_KEY_GOOGLE_PATH,
    TRANSLATION_KEY_GOOGLE_PORT,
    TRANSLATION_KEY_GOOGLE_SCHEME,
    TRANSLATION_KEY_GOOGLE_TIMEOUT_SECONDS,
    TRANSLATION_KEY_SOURCE_LANGUAGE,
    TRANSLATION_KEY_SUGGESTIONS_TABLE,
    TRANSLATION_KEY_TARGET_LANGUAGE,
    TRANSLATION_KEY_USE_RST_HANDLERS,
)
from src.config.home_directory import (
    application_root,
    is_absolute_path_text,
    resolve_home_directory,
    resolve_relative_path,
)


@dataclass(frozen=True)
class BlenderGitConfig:
    """Resolved config values for the isolated find-replace product."""

    test_po_path: Path
    output_dir: Path


def _resolve_repo_root(repo_root: Optional[Path], config_path: Optional[Path] = None) -> Path:
    """Resolve the product root used for config loading."""
    if repo_root is not None:
        candidate = Path(repo_root).expanduser().resolve()
        if candidate.is_file():
            return candidate.parent
        return candidate
    if config_path is not None:
        return Path(config_path).expanduser().resolve().parent
    return application_root()


def _resolve_config_path(repo_root: Optional[Path], config_path: Optional[Path]) -> Path:
    """Resolve the YAML config path."""
    if config_path is not None:
        return Path(config_path).expanduser().resolve()
    return _resolve_repo_root(repo_root) / CONFIG_FILENAME


def _read_config_lines(config_path: Path) -> Dict[str, str]:
    """Read raw key/value pairs from the YAML config file."""
    values: Dict[str, str] = {}
    if not config_path.exists():
        return values
    for line in config_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        values[key.strip()] = value.strip().strip("'\"")
    return values


def _parse_value(raw: str) -> Any:
    """Parse a raw scalar value from the YAML config."""
    if raw == DEFAULT_EMPTY_TEXT:
        return DEFAULT_EMPTY_TEXT
    lowered = raw.lower()
    if lowered in {"true", "false"}:
        return lowered == "true"
    if lowered.isdigit():
        return int(lowered)
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return raw


def _insert_dotted_key(target: Dict[str, Any], key: str, value: Any) -> None:
    """Insert a value into a nested dict using dotted keys."""
    parts = [part.strip() for part in key.split(".") if part.strip()]
    if not parts:
        return
    current: Dict[str, Any] = target
    for part in parts[:-1]:
        if part not in current or not isinstance(current[part], dict):
            current[part] = {}
        current = current[part]
    current[parts[-1]] = value


def _expand_config(raw: Mapping[str, str]) -> Dict[str, Any]:
    """Expand raw key/value pairs into a nested dictionary."""
    expanded: Dict[str, Any] = {}
    for key, value in raw.items():
        _insert_dotted_key(expanded, key, _parse_value(value))
    return expanded


def _merge_dicts(base: Dict[str, Any], override: Mapping[str, Any]) -> Dict[str, Any]:
    """Merge override onto base recursively and return base."""
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge_dicts(base[key], value)
        else:
            base[key] = value
    return base


def _home_directory_from_config(root: Path, config: Mapping[str, Any]) -> Path:
    """Return the resolved home directory from a merged config dictionary."""
    metadata_value = config.get(CONFIG_METADATA_HOME_DIRECTORY)
    if metadata_value:
        return Path(str(metadata_value)).expanduser().resolve()
    return resolve_home_directory(root, config.get(CONFIG_KEY_HOME_DIRECTORY, DEFAULT_HOME_DIRECTORY))


def _resolve_path(home_directory: Path, value: str | Path) -> Path:
    """Resolve a config path relative to the configured home directory.

    Legacy persisted config may still hold absolute paths written before the
    home-directory migration. Those are accepted as-is rather than rejected, so
    that opening the app / Config Editor never fails on pre-migration state.
    """
    if is_absolute_path_text(value):
        return Path(str(value)).expanduser().resolve()
    return resolve_relative_path(home_directory, value)


def _path_is_existing_directory(path: Path) -> bool:
    """Return whether *path* exists and points at a directory."""
    path_exists = path.exists()
    path_is_directory = path.is_dir()
    return path_exists and path_is_directory


def load_config_dict(
    repo_root: Optional[Path] = None,
    config_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Load and resolve config as a nested dictionary."""
    root = _resolve_repo_root(repo_root, config_path=config_path)
    resolved_config_path = _resolve_config_path(repo_root, config_path)
    raw = _read_config_lines(resolved_config_path)
    parsed = _expand_config(raw)

    state_path: Optional[Path] = None
    try:
        from src.gui.common.app_state_pkg.paths import get_state_path

        state_path = get_state_path()
    except Exception:
        state_path = None

    from src.config.product_settings_resolver import resolve_merged_product_dict

    merged = resolve_merged_product_dict(yaml_expanded=parsed, state_path=state_path)
    home_directory = _home_directory_from_config(root, merged)
    merged[CONFIG_METADATA_REPO_ROOT] = root
    merged[CONFIG_METADATA_HOME_DIRECTORY] = home_directory
    merged[CONFIG_METADATA_CONFIG_PATH] = resolved_config_path
    return merged


def load_config(
    repo_root: Optional[Path] = None,
    config_path: Optional[Path] = None,
) -> BlenderGitConfig:
    """Load and resolve find-replace config from YAML."""
    root = _resolve_repo_root(repo_root, config_path=config_path)
    config = load_config_dict(root, config_path=config_path)
    home_directory = _home_directory_from_config(root, config)
    test_po_path = _resolve_path(home_directory, config.get(CONFIG_KEY_TEST_PO_PATH, DEFAULT_EMPTY_TEXT))
    output_dir_value = config.get(CONFIG_KEY_OUTPUT_DIR) or config.get(CONFIG_SECTION_PATHS, {}).get(PATH_KEY_OUTPUT_DIR)
    output_dir = _resolve_path(home_directory, output_dir_value)
    return BlenderGitConfig(test_po_path=test_po_path, output_dir=output_dir)


def get_test_po_path(repo_root: Optional[Path] = None) -> Path:
    """Return the configured PO file path for tests."""
    return load_config(repo_root).test_po_path


def get_export_path(repo_root: Optional[Path] = None) -> Path:
    """Return the configured directory for fuzzy exports."""
    root = _resolve_repo_root(repo_root)
    config = load_config_dict(root)
    raw_path = (
        config.get(CONFIG_SECTION_CONFIG, {})
        .get(CONFIG_SECTION_TRANSLATION, {})
        .get(TRANSLATION_KEY_EXPORT_PATH, DEFAULT_EXPORT_PATH)
    )
    home_directory = _home_directory_from_config(root, config)
    return _resolve_path(home_directory, raw_path)


def get_plural_test_po_path(repo_root: Optional[Path] = None) -> Path:
    """Return the configured plural-only PO file path for tests."""
    config = load_config_dict(repo_root)
    root = _resolve_repo_root(repo_root)
    home_directory = _home_directory_from_config(root, config)
    return _resolve_path(home_directory, config.get(CONFIG_KEY_PLURAL_TEST_PO_PATH, DEFAULT_EMPTY_TEXT))


def get_output_dir(repo_root: Optional[Path] = None) -> Path:
    """Return the configured output directory."""
    return load_config(repo_root).output_dir


def get_find_replace_dir(repo_root: Optional[Path] = None) -> Path:
    """Return the configured find-replace workspace directory."""
    return get_path(PATH_KEY_FIND_REPLACE_DIR, repo_root=repo_root) or _resolve_path(
        get_home_directory(repo_root),
        DEFAULT_PRODUCT_ROOT,
    )


def get_find_replace_output_dir(repo_root: Optional[Path] = None) -> Path:
    """Return the configured find-replace output directory."""
    return get_path(PATH_KEY_FIND_REPLACE_OUTPUT_DIR, repo_root=repo_root) or _resolve_path(
        get_home_directory(repo_root),
        DEFAULT_OUTPUT_DIR,
    )


def get_find_replace_history_dir(repo_root: Optional[Path] = None) -> Path:
    """Return the configured find-replace history directory."""
    return get_path(PATH_KEY_FIND_REPLACE_HISTORY_DIR, repo_root=repo_root) or _resolve_path(
        get_home_directory(repo_root),
        DEFAULT_FIND_REPLACE_HISTORY_DIR,
    )


def get_default_po_directory(repo_root: Optional[Path] = None) -> Path:
    """Return the configured default PO directory."""
    return get_path(PATH_KEY_DEFAULT_PO_DIRECTORY, repo_root=repo_root) or _resolve_path(
        get_home_directory(repo_root),
        DEFAULT_LEGACY_PO_DIRECTORY,
    )


def get_section(section: str, repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Return a section dictionary from the config."""
    config = load_config_dict(repo_root)
    raw_section = config.get(section, {})
    return dict(raw_section) if isinstance(raw_section, dict) else {}


def get_value(section: str, key: str, default: Any = None, repo_root: Optional[Path] = None) -> Any:
    """Return a value from a config section."""
    config = load_config_dict(repo_root)
    section_data = config.get(section, {})
    if isinstance(section_data, dict):
        return section_data.get(key, default)
    return default


def get_path(key: str, default: Optional[Path] = None, *, repo_root: Optional[Path] = None) -> Optional[Path]:
    """Return a path from the `paths` section."""
    config = load_config_dict(repo_root)
    raw_paths = config.get(CONFIG_SECTION_PATHS, {})
    if not isinstance(raw_paths, dict):
        return default
    raw = raw_paths.get(key)
    if raw is None:
        return default
    root = _resolve_repo_root(repo_root)
    home_directory = _home_directory_from_config(root, config)
    return _resolve_path(home_directory, raw)


def get_home_directory(repo_root: Optional[Path] = None) -> Path:
    """Return the configured app home directory."""
    root = _resolve_repo_root(repo_root)
    config = load_config_dict(root)
    return _home_directory_from_config(root, config)


def get_server_url(repo_root: Optional[Path] = None) -> str:
    """Return the configured FastAPI base URL."""
    config = load_config_dict(repo_root)
    server = config.get(CONFIG_SECTION_SERVER, {})
    if isinstance(server, dict):
        url = server.get(SERVER_KEY_FASTAPI_URL)
        if url:
            return str(url).rstrip("/")
        host = server.get(SERVER_KEY_HOST, DEFAULT_SERVER_HOST)
        port = server.get(SERVER_KEY_FASTAPI_PORT, DEFAULT_SERVER_PORT)
        return f"http://{host}:{port}"
    return DEFAULT_SERVER_URL


def get_find_replace_db_path(repo_root: Optional[Path] = None) -> Path:
    """Return the find/replace database path."""
    return get_path(PATH_KEY_FIND_REPLACE_DB_PATH, repo_root=repo_root) or Path()


def get_find_replace_cache_db_path(repo_root: Optional[Path] = None) -> Path:
    """Return the find/replace cache database path."""
    return get_path(PATH_KEY_FIND_REPLACE_CACHE_DB_PATH, repo_root=repo_root) or Path()


def get_find_replace_changesets_db_path(repo_root: Optional[Path] = None) -> Path:
    """Return the find/replace changesets database path."""
    return get_path(PATH_KEY_FIND_REPLACE_CHANGESETS_DB_PATH, repo_root=repo_root) or Path()


def get_review_sessions_db_path(repo_root: Optional[Path] = None) -> Path:
    """Return the review sessions database path."""
    return get_path(PATH_KEY_REVIEW_SESSIONS_DB_PATH, repo_root=repo_root) or Path()


def is_review_autosave_enabled(repo_root: Optional[Path] = None) -> bool:
    """Return whether review autosave is enabled."""
    value = get_value(
        CONFIG_SECTION_REVIEW,
        REVIEW_KEY_AUTOSAVE_ENABLED,
        default=DEFAULT_REVIEW_AUTOSAVE_ENABLED,
        repo_root=repo_root,
    )
    return bool(value)


def get_review_autosave_interval(repo_root: Optional[Path] = None) -> int:
    """Return review autosave interval in seconds."""
    value = get_value(
        CONFIG_SECTION_REVIEW,
        REVIEW_KEY_AUTOSAVE_INTERVAL,
        default=DEFAULT_REVIEW_AUTOSAVE_INTERVAL,
        repo_root=repo_root,
    )
    try:
        interval = int(value)
    except (TypeError, ValueError):
        interval = DEFAULT_REVIEW_AUTOSAVE_INTERVAL
    return max(1, interval)


def get_chat_database_path(repo_root: Optional[Path] = None) -> Path:
    """Return the chat history database path."""
    config = load_config_dict(repo_root)
    chat_db = config.get(CONFIG_SECTION_CHAT_DATABASE, {})
    if isinstance(chat_db, dict):
        raw = chat_db.get(CONFIG_KEY_PATH)
        if raw:
            root = _resolve_repo_root(repo_root)
            config_home = _home_directory_from_config(root, config)
            return _resolve_path(config_home, raw)
    return _resolve_path(get_home_directory(repo_root), DEFAULT_LEGACY_CHAT_DATABASE_PATH)


def get_chat_markdown_dir(repo_root: Optional[Path] = None) -> Path:
    """Return the chat history markdown directory path."""
    config = load_config_dict(repo_root)
    chat_db = config.get(CONFIG_SECTION_CHAT_DATABASE, {})
    if isinstance(chat_db, dict):
        raw = chat_db.get(CHAT_DATABASE_KEY_MARKDOWN_DIR)
        if raw:
            root = _resolve_repo_root(repo_root)
            config_home = _home_directory_from_config(root, config)
            return _resolve_path(config_home, raw)
    return _resolve_path(get_home_directory(repo_root), DEFAULT_LEGACY_CHATS_DIR)


def get_po_dicts_db_path(repo_root: Optional[Path] = None) -> Path:
    """Return the PO dictionary database path."""
    return get_path(PATH_KEY_PO_DICTS_DB_PATH, repo_root=repo_root) or Path()


def get_dictionary_files(repo_root: Optional[Path] = None) -> Dict[str, Path]:
    """Return dictionary file mappings with resolved Paths."""
    config = load_config_dict(repo_root)
    mapping = config.get(CONFIG_SECTION_DICTIONARY_FILES, {})
    if not isinstance(mapping, dict):
        return {}
    root = _resolve_repo_root(repo_root)
    home_directory = _home_directory_from_config(root, config)
    return {key: _resolve_path(home_directory, value) for key, value in mapping.items()}


def get_database_tables(repo_root: Optional[Path] = None) -> Dict[str, str]:
    """Return dictionary table mappings from config."""
    config = load_config_dict(repo_root)
    database = config.get(CONFIG_SECTION_DATABASE, {})
    if isinstance(database, dict):
        tables = database.get(CONFIG_KEY_TABLES, {})
        if isinstance(tables, dict):
            return {str(key): str(value) for key, value in tables.items()}
    return {}


class ProjectConfig:
    """Compatibility wrapper that exposes project config helpers."""

    _default_instance: ClassVar[Optional["ProjectConfig"]] = None

    def __new__(
        cls,
        config_path: Optional[Path | str] = None,
        repo_root: Optional[Path] = None,
    ) -> "ProjectConfig":
        """Reuse the default project config instance across no-arg callers."""
        is_project_config_class = cls is ProjectConfig
        is_default_project_config = config_path is None and repo_root is None
        should_reuse_default_instance = is_project_config_class and is_default_project_config
        if should_reuse_default_instance:
            if cls._default_instance is None:
                cls._default_instance = super().__new__(cls)
            return cls._default_instance
        return super().__new__(cls)

    def __init__(
        self,
        config_path: Optional[Path | str] = None,
        repo_root: Optional[Path] = None,
    ) -> None:
        is_default_project_config = config_path is None and repo_root is None
        if is_default_project_config and getattr(self, "_is_initialized", False):
            return
        resolved_config_path = Path(config_path).expanduser() if config_path is not None else None
        if resolved_config_path is None:
            self._config_path = None
            self._repo_root = _resolve_repo_root(repo_root, config_path=None)
        elif _path_is_existing_directory(resolved_config_path):
            self._repo_root = resolved_config_path.resolve()
            self._config_path = None
        else:
            self._config_path = resolved_config_path.resolve()
            self._repo_root = _resolve_repo_root(repo_root, config_path=self._config_path)
        self._is_initialized = True

    @classmethod
    def invalidate_default_instance(cls) -> None:
        """Drop the shared default instance so the next ``ProjectConfig()`` recreates it."""
        cls._default_instance = None

    def _config(self) -> Dict[str, Any]:
        return load_config_dict(self._repo_root, config_path=self._config_path)

    def _raw_section(self, section: str) -> Dict[str, Any]:
        if self._config_path is None:
            return {}
        raw_config = _expand_config(_read_config_lines(self._config_path))
        raw_section = raw_config.get(section, {})
        return dict(raw_section) if isinstance(raw_section, dict) else {}

    def get_repo_root(self) -> Path:
        return self._repo_root

    def get_home_directory(self) -> Path:
        return _home_directory_from_config(self._repo_root, self._config())

    def get_section(self, section: str) -> Dict[str, Any]:
        config = self._config()
        raw_section = config.get(section, {})
        return dict(raw_section) if isinstance(raw_section, dict) else {}

    def get(self, section: str, key: str, default: Any = None) -> Any:
        return self.get_section(section).get(key, default)

    def get_path(self, key: str, default: Optional[Path] = None) -> Optional[Path]:
        raw_paths = self._config().get(CONFIG_SECTION_PATHS, {})
        if not isinstance(raw_paths, dict):
            return default
        raw = raw_paths.get(key)
        if raw is None:
            return default
        return _resolve_path(self.get_home_directory(), raw)

    @property
    def dictionary_files(self) -> Dict[str, Path]:
        mapping = self._config().get(CONFIG_SECTION_DICTIONARY_FILES, {})
        if not isinstance(mapping, dict):
            return {}
        home_directory = self.get_home_directory()
        return {key: _resolve_path(home_directory, value) for key, value in mapping.items()}

    def get_database_path(self) -> Optional[Path]:
        return self.get_path(PATH_KEY_PO_DICTS_DB_PATH)

    def get_dictionary_path(self, dict_name: str) -> Optional[Path]:
        return self.dictionary_files.get(dict_name)

    def get_table_name(self, dict_name: str) -> Optional[str]:
        database = self._config().get(CONFIG_SECTION_DATABASE, {})
        if not isinstance(database, dict):
            return None
        tables = database.get(CONFIG_KEY_TABLES, {})
        if not isinstance(tables, dict):
            return None
        value = tables.get(dict_name)
        return str(value) if value is not None else None

    def get_target_language(self, default: str = DEFAULT_TARGET_LANGUAGE) -> str:
        raw = self.get_section(CONFIG_SECTION_TRANSLATION).get(TRANSLATION_KEY_TARGET_LANGUAGE, default)
        if not isinstance(raw, str) or not raw.strip():
            return default
        return raw.strip().lower()

    def get_source_language(self, default: str = DEFAULT_SOURCE_LANGUAGE) -> str:
        raw = self.get_section(CONFIG_SECTION_TRANSLATION).get(TRANSLATION_KEY_SOURCE_LANGUAGE, default)
        if not isinstance(raw, str) or not raw.strip():
            return default
        return raw.strip().lower()

    def get_use_rst_handlers(self, default: bool = DEFAULT_USE_RST_HANDLERS) -> bool:
        """Return whether Translate / source tools use the RST markup handler pipeline."""
        raw = self.get_section(CONFIG_SECTION_TRANSLATION).get(TRANSLATION_KEY_USE_RST_HANDLERS, default)
        if isinstance(raw, bool):
            return raw
        if isinstance(raw, str):
            lowered = raw.strip().lower()
            if lowered in {DEFAULT_EMPTY_TEXT, CONFIG_BOOL_DEFAULT_TEXT}:
                return default
            if lowered in CONFIG_TRUE_VALUES:
                return True
            if lowered in CONFIG_FALSE_VALUES:
                return False
        if isinstance(raw, (int, float)):
            return bool(int(raw))
        return default

    def get_google_translate_scheme(self, default: str = DEFAULT_GOOGLE_SCHEME) -> str:
        raw = self.get_section(CONFIG_SECTION_TRANSLATION).get(TRANSLATION_KEY_GOOGLE_SCHEME, default)
        if not isinstance(raw, str) or not raw.strip():
            return default
        return raw.strip().lower()

    def get_google_translate_host(self, default: str = DEFAULT_GOOGLE_HOST) -> str:
        raw = self.get_section(CONFIG_SECTION_TRANSLATION).get(TRANSLATION_KEY_GOOGLE_HOST, default)
        if not isinstance(raw, str) or not raw.strip():
            return default
        return raw.strip()

    def get_google_translate_port(self, default: int = DEFAULT_GOOGLE_PORT) -> int:
        raw = self.get_section(CONFIG_SECTION_TRANSLATION).get(TRANSLATION_KEY_GOOGLE_PORT, default)
        try:
            return int(raw)
        except (TypeError, ValueError):
            return default

    def get_google_translate_path(self, default: str = DEFAULT_GOOGLE_PATH) -> str:
        raw = self.get_section(CONFIG_SECTION_TRANSLATION).get(TRANSLATION_KEY_GOOGLE_PATH, default)
        if not isinstance(raw, str) or not raw.strip():
            return default
        value = raw.strip()
        return value if value.startswith("/") else f"/{value}"

    def get_google_translate_timeout_seconds(self, default: int = DEFAULT_GOOGLE_TIMEOUT_SECONDS) -> int:
        raw = self.get_section(CONFIG_SECTION_TRANSLATION).get(TRANSLATION_KEY_GOOGLE_TIMEOUT_SECONDS, default)
        try:
            timeout_seconds = int(raw)
        except (TypeError, ValueError):
            return default
        return max(1, timeout_seconds)

    def get_suggestions_database_path(self) -> Optional[Path]:
        raw = self.get_section(CONFIG_SECTION_TRANSLATION).get(TRANSLATION_KEY_DATABASE_PATH)
        if raw is None:
            return None
        return _resolve_path(self.get_home_directory(), raw)

    def get_suggestions_table_name(self) -> str:
        raw = self.get_section(CONFIG_SECTION_TRANSLATION).get(TRANSLATION_KEY_SUGGESTIONS_TABLE, DB_TABLE_SUGGESTIONS)
        if not isinstance(raw, str) or not raw.strip():
            return DB_TABLE_SUGGESTIONS
        return raw.strip()

    def get_po_tables(self) -> Dict[str, Path]:
        configured_tables = self._raw_section(CONFIG_SECTION_PO_TABLES) or self.get_section(CONFIG_SECTION_PO_TABLES)
        home_directory = self.get_home_directory()
        return {
            str(name): _resolve_path(home_directory, value)
            for name, value in configured_tables.items()
        }

    def get_po_path(self, table_name: str) -> Optional[Path]:
        return self.get_po_tables().get(table_name)

    def get_output_dir(self) -> Path:
        return get_output_dir(repo_root=self._repo_root)

    def get_find_replace_dir(self) -> Path:
        return get_find_replace_dir(repo_root=self._repo_root)

    def get_find_replace_output_dir(self) -> Path:
        return get_find_replace_output_dir(repo_root=self._repo_root)

    def get_find_replace_history_dir(self) -> Path:
        return get_find_replace_history_dir(repo_root=self._repo_root)

    def get_default_po_directory(self) -> Path:
        return get_default_po_directory(repo_root=self._repo_root)

    def get_project_files_dir(self) -> Path:
        return get_path(PATH_KEY_PROJECT_FILES_DIR, repo_root=self._repo_root) or _resolve_path(
            self.get_home_directory(),
            DEFAULT_PROJECT_FILES_DIR,
        )

    def get_chats_dir(self) -> Path:
        return get_path(PATH_KEY_CHATS_DIR, repo_root=self._repo_root) or _resolve_path(
            self.get_home_directory(),
            DEFAULT_LEGACY_CHATS_DIR,
        )

    def get_logging_config_path(self) -> Path:
        return get_path(PATH_KEY_LOGGING_CONFIG_PATH, repo_root=self._repo_root) or _resolve_path(
            self.get_home_directory(),
            DEFAULT_LOGGING_CONFIG_PATH,
        )

    def get_chat_database_path(self) -> Path:
        return get_chat_database_path(repo_root=self._repo_root)


__all__ = [
    "BlenderGitConfig",
    "ProjectConfig",
    "get_chat_database_path",
    "get_chat_markdown_dir",
    "get_database_tables",
    "get_default_po_directory",
    "get_dictionary_files",
    "get_find_replace_cache_db_path",
    "get_find_replace_changesets_db_path",
    "get_find_replace_db_path",
    "get_find_replace_dir",
    "get_find_replace_history_dir",
    "get_find_replace_output_dir",
    "get_home_directory",
    "get_output_dir",
    "get_path",
    "get_plural_test_po_path",
    "get_po_dicts_db_path",
    "get_review_autosave_interval",
    "get_review_sessions_db_path",
    "get_section",
    "get_server_url",
    "get_test_po_path",
    "get_value",
    "is_review_autosave_enabled",
    "load_config",
    "load_config_dict",
]
