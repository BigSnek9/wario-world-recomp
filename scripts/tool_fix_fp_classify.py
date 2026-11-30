"""Inline NaN / infinity tests in the generated code's floating-point helpers (2026-11-30).

The game module is compiled with clang-cl against the UCRT, whose isnan() / isinf() macros call
_dclass() in ucrtbase.dll. GXRuntime's FP helpers (ppc_fadds, ppc_fmuls, ppc_fma, ...) run them
several times per guest floating-point instruction; a sampling profile had ucrtbase!_dclass at
7 % of the emulation thread. clang's builtins test the same IEEE classes inline (a bit test, no
floating-point exception, also under /fp:strict), so results are unchanged. MSVC builds keep the
UCRT macros.
"""

OLD = '#include "core/cpu.h"\n#include <math.h>\n'
NEW = OLD + """
/* clang-cl: the UCRT's isnan / isinf call _dclass in ucrtbase.dll for every test. The builtins
   test the same IEEE classes inline and raise no floating-point exception. */
#if defined(__clang__)
#undef isnan
#undef isinf
#define isnan(x) __builtin_isnan(x)
#define isinf(x) __builtin_isinf(x)
#endif
"""


def apply(replace, runtime):
    replace(runtime / "vendor/dolphin/GXRuntime/src/core/cpu_interpreter_private.h", OLD, NEW)
