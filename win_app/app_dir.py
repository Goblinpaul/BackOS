"""Where this PC keeps its settings, logs and crash logs.

APP_DIR_NAME is the only place the folder name lives (%LOCALAPPDATA%\\<name>\\): changing the
product name later is changing this one line. The official Beamer keeps its files in
LEGACY_DIR_NAME, which this app only ever reads from, once, to carry the pairing over.
"""

import logging
import os
import shutil
import tempfile
from pathlib import Path

APP_DIR_NAME = "WindowsOS"
LEGACY_DIR_NAME = "Beamer"
SETTINGS_NAME = "settings.json"
# Single-instance lock and activation server: our own, so this app and the official Beamer
# (which holds "Local\\Beamer.Receiver") can both be started in the same session.
INSTANCE_NAME = "WindowsOS.Receiver"
LEGACY_INSTANCE_NAME = "Beamer.Receiver"

LOGGER = logging.getLogger(__name__)


def base_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CONFIG_HOME")
    return Path(base) if base else Path.home() / ".config"


def app_dir() -> Path:
    return base_dir() / APP_DIR_NAME


def legacy_dir() -> Path:
    return base_dir() / LEGACY_DIR_NAME


def migrate_legacy_settings(new_settings: Path, legacy_settings: Path = None) -> str:
    """Copy the official Beamer's settings.json (this PC's identity and its pairings live in it)
    into the new folder the first time, and say what happened. Never moves, changes or deletes the
    old file. Returns "copied", "already-there", "no-legacy" or "failed:<reason>"; never raises.

    The copy goes to a temporary name in the new folder and is renamed into place once complete
    and verified, so a failure leaves no settings.json at all and the next start tries again."""
    new_settings = Path(new_settings)
    legacy_settings = Path(legacy_settings) if legacy_settings is not None else legacy_dir() / SETTINGS_NAME
    if new_settings.exists():
        return "already-there"
    if not legacy_settings.is_file():
        return "no-legacy"
    temporary = None
    try:
        new_settings.parent.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(dir=new_settings.parent, prefix=".settings-copy-", suffix=".tmp")
        os.close(handle)
        temporary = Path(name)
        shutil.copyfile(legacy_settings, temporary)
        if temporary.read_bytes() != legacy_settings.read_bytes():
            raise OSError("the copy does not match the original")
        os.replace(temporary, new_settings)
        temporary = None
        return "copied"
    except OSError as exc:
        return f"failed:{exc}"
    finally:
        if temporary is not None:
            try:
                temporary.unlink()
            except OSError:
                pass


def log_migration(outcome: str) -> None:
    if outcome == "copied":
        LOGGER.info("First start of %s: copied %s from %s (the original is untouched); log files are not copied",
                    APP_DIR_NAME, SETTINGS_NAME, legacy_dir())
    elif outcome.startswith("failed"):
        LOGGER.warning("Could not copy the settings from %s, starting with none: %s", legacy_dir(), outcome)
    else:
        LOGGER.info("Settings migration from %s: %s", legacy_dir(), outcome)
