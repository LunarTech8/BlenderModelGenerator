from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from enum import Enum, auto
from pathlib import Path

EDITOR_SCRIPT = Path(__file__).with_name('BlenderModelMaterialPostprocessor.cs')
UNITY_TOOL_FOLDER = Path('Assets', 'BlenderModelGenerator', 'Editor')
MATERIAL_MARKER_SUFFIX = '.bmg.json'
MATERIAL_MARKER_CONTENT = b'{"generator":"BlenderModelGenerator"}\n'
EXCLUSIVE_BINARY_MODE = 'xb'


# Data code:
class IntegrationText(Enum):
	CONFLICT = auto()

def lookupIntegrationText(key: IntegrationText, path: Path) -> str:
	match key:
		case IntegrationText.CONFLICT:
			return f'Unity material integration will not overwrite {path}. Move or update that file and try again.'

def makeMaterialMarkerPath(model: Path) -> Path:
	return model.with_name(f'{model.name}{MATERIAL_MARKER_SUFFIX}')

# Functional code:
@contextmanager
def installMaterialIntegration(project: Path | None, models: Sequence[Path]) -> Iterator[None]:
	created: list[Path] = []
	try:
		if project is not None:
			script = project / UNITY_TOOL_FOLDER / EDITOR_SCRIPT.name
			files = {script: EDITOR_SCRIPT.read_bytes()}
			files.update({makeMaterialMarkerPath(model): MATERIAL_MARKER_CONTENT for model in models})
			for path, contents in files.items():
				if path.resolve() != path or path.exists() and (not path.is_file() or path.read_bytes() != contents):
					raise FileExistsError(lookupIntegrationText(IntegrationText.CONFLICT, path))
				if not path.exists():
					path.parent.mkdir(parents=True, exist_ok=True)
					with path.open(EXCLUSIVE_BINARY_MODE) as file:
						created.append(path)
						file.write(contents)
		yield
	except OSError:
		for path in reversed(created):
			path.unlink(missing_ok=True)
		raise