"""Compatibility entry point for the reversible dock recipe.

The assembly and verification recipe live in the mechanism library
(methods/mechanism-library/native/reversible_dock/) so that a relocated
library copy is self-contained. This wrapper loads it by file path.
"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_RECIPE = Path(__file__).resolve().parents[2] / "methods" / "mechanism-library" / "native" / "reversible_dock" / "checks.py"
_spec = spec_from_file_location("_mechlib_reversible_dock_checks", _RECIPE)
_module = module_from_spec(_spec)
_spec.loader.exec_module(_module)

verify, main, route = _module.verify, _module.main, _module.route
CASES, NEGATIVE_CONTROLS, NOMINAL = _module.CASES, _module.NEGATIVE_CONTROLS, _module.NOMINAL

if __name__ == "__main__":
    raise SystemExit(main())
