import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
APP_FILE = BASE_DIR / "app.py"

spec = spec_from_file_location("onegov_entry", APP_FILE)

if spec is None or spec.loader is None:
    raise ImportError("Could not load OneGov PH application.")

module = module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

app = module.app