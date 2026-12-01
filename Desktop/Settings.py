import json
import os
from collections.abc import Mapping
from enum import Enum, auto
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Final

APPDATA_VARIABLE = 'APPDATA'
SETTINGS_DIRECTORY = 'BlenderModelGenerator'
SETTINGS_FILENAME = 'Settings.json'
SETTINGS_ENCODING = 'utf-8'
SETTINGS_WRITE_MODE = 'w'
SETTINGS_TEMP_SUFFIX = '.tmp'
BLENDER_SETTING = 'blenderExecutable'
UNITY_SETTING = 'useUnity'
PREVIEW_SETTING = 'showPreviews'
TARGET_SETTING = 'targetFolder'
RECIPE_SETTINGS = 'recipeParameters'
JSON_INDENT: Final = '\t'
DEFAULT_SETTINGS_PATH = Path(os.environ.get(APPDATA_VARIABLE, str(Path.home()))) / SETTINGS_DIRECTORY / SETTINGS_FILENAME


# Data code:
class SettingsText(Enum):
	INVALID_CONTENT = auto()

def lookupSettingsText(key: SettingsText, path: Path) -> str:
	match key:
		case SettingsText.INVALID_CONTENT:
			return f'Settings must contain a JSON object: {path}.'

# Functional code:
def loadSettings(path: Path) -> dict[str, object]:
	try:
		settings = json.loads(path.read_text(encoding=SETTINGS_ENCODING))
	except FileNotFoundError:
		return {}
	if not isinstance(settings, dict):
		raise ValueError(lookupSettingsText(SettingsText.INVALID_CONTENT, path))
	return settings

def saveSettings(path: Path, settings: Mapping[str, object]) -> None:
	path.parent.mkdir(parents=True, exist_ok=True)
	file = NamedTemporaryFile(mode=SETTINGS_WRITE_MODE, encoding=SETTINGS_ENCODING, dir=path.parent, suffix=SETTINGS_TEMP_SUFFIX, delete=False)
	staged = Path(file.name)
	try:
		with file:
			json.dump(dict(settings), file, indent=JSON_INDENT)
		staged.replace(path)
	finally:
		staged.unlink(missing_ok=True)