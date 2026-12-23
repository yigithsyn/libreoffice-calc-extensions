import importlib.util
import math
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch


PYCALC_PATH = Path(__file__).resolve().parents[1] / "pycalc-extension" / "PyCalc.py"


def load_pycalc():
    unohelper = types.ModuleType("unohelper")
    unohelper.Base = type("Base", (), {})
    unohelper.ImplementationHelper = type(
        "ImplementationHelper",
        (),
        {"addImplementation": lambda self, *args: None},
    )

    interface = type("XPyMath", (), {})
    package_names = (
        "org",
        "org.yigithsyn",
        "org.yigithsyn.calc",
        "org.yigithsyn.calc.pycalc",
    )
    modules = {name: types.ModuleType(name) for name in package_names}
    modules["org.yigithsyn.calc.pycalc"].XPyMath = interface
    with patch.dict(sys.modules, {"unohelper": unohelper, **modules}):
        spec = importlib.util.spec_from_file_location("pycalc_component", PYCALC_PATH)
        if spec is None or spec.loader is None:
            raise RuntimeError("Unable to load PyCalc.py for tests.")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module.PyCalc(None)


class PyCalcTests(unittest.TestCase):
    def setUp(self):
        self.pycalc = load_pycalc()

    def test_math_functions(self):
        self.assertEqual(self.pycalc.sqrt(9), 3)
        self.assertEqual(self.pycalc.pow(2, 3), 8)
        self.assertAlmostEqual(self.pycalc.sin(math.pi / 2), 1)

    def test_linspace_returns_vertical_array_with_endpoints(self):
        with patch.dict(sys.modules, {"numpy": None}):
            values = self.pycalc.linspace(1, 5, 5)

        self.assertEqual(values, ((1.0,), (2.0,), (3.0,), (4.0,), (5.0,)))

    def test_linspace_single_value_and_invalid_count(self):
        with patch.dict(sys.modules, {"numpy": None}):
            self.assertEqual(self.pycalc.linspace(7, 9, 1), ((7.0,),))
            with self.assertRaisesRegex(ValueError, "num must be greater than or equal to 1"):
                self.pycalc.linspace(7, 9, 0)


if __name__ == "__main__":
    unittest.main()
