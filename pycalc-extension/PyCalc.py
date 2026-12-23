import math

import unohelper
from org.yigithsyn.calc.pycalc import XPyMath


class PyCalc(unohelper.Base, XPyMath):
    def __init__(self, context):
        self.context = context

    def sqrt(self, value):
        return math.sqrt(value)

    def pow(self, base, exponent):
        return math.pow(base, exponent)

    def sin(self, value):
        return math.sin(value)

    def linspace(self, start, stop, num):
        if num < 1:
            raise ValueError("num must be greater than or equal to 1")

        try:
            import numpy as np

            values = np.linspace(start, stop, num=num)
        except ImportError:
            if num == 1:
                values = (float(start),)
            else:
                step = (stop - start) / (num - 1)
                values = tuple(float(start + index * step) for index in range(num))

        return tuple((float(value),) for value in values)


def create_instance(context):
    return PyCalc(context)


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(
    create_instance,
    "org.yigithsyn.calc.pycalc.PyCalc",
    ("com.sun.star.sheet.AddIn",),
)
