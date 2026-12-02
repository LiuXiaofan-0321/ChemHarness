"""Typed, unit-annotated solution structures: the model supplies structure, trusted sources supply values,
exact checks verify.

A *structure* is a JSON object the model writes for a numerical physics/chemistry problem:

    {"target":   {"expr": "w", "unit": "kJ", "kind": "work_by_system", "name": "work done by the gas"},
     "given":    [{"symbol": "T", "value": 298.15, "unit": "K", "from": "problem"}, ...],
     "constants":[{"symbol": "R", "name": "R", "model_value": 8.314, "unit": "J/(mol*K)"}, ...],
     "substances":[{"symbol": "M_CO2", "formula": "CO2", "model_value": 44.01}, ...],
     "steps":    [{"symbol": "n", "expr": "m / M_CO2"}, {"symbol": "w", "expr": "-n*R*T*log(V2/V1)"}],
     "estimate": -1.5}

Values are then taken from trusted sources, never from the model:
  * physical constants from scipy.constants (CODATA 2022), looked up by *name* (`CONSTANTS`);
  * molar masses from `periodictable` (IUPAC standard atomic weights), looked up by *formula*;
  * unit conversion by `pint`;
  * arithmetic by a sandboxed executor (the structure is compiled into a self-contained program by
    `compile_program`; the caller runs it in the sandbox and parses the JSON line it prints).
Exact checks on the result: evaluation errors, unknown units, dimensional consistency with the requested
unit, the textbook (IUPAC) sign convention for work, and an order-of-magnitude comparison with an independent
estimate. `check_result` turns the sandbox output into a list of named failures for a targeted repair prompt.

The `model_value` fields are only used by the ablation "LLM structure but values from the model".
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field

# ------------------------------------------------------------------ trusted sources: constants
# name -> (scipy.constants attribute or physical_constants key, pint unit, description shown to the model)
CONSTANTS: dict[str, tuple[str, str, str]] = {
    "R": ("R", "J/(mol*K)", "molar gas constant"),
    "k_B": ("k", "J/K", "Boltzmann constant"),
    "N_A": ("N_A", "1/mol", "Avogadro constant"),
    "h": ("h", "J*s", "Planck constant"),
    "hbar": ("hbar", "J*s", "reduced Planck constant"),
    "c": ("c", "m/s", "speed of light in vacuum"),
    "e": ("e", "C", "elementary charge"),
    "m_e": ("m_e", "kg", "electron mass"),
    "m_p": ("m_p", "kg", "proton mass"),
    "m_n": ("m_n", "kg", "neutron mass"),
    "m_u": ("atomic mass constant", "kg", "atomic mass constant (1 u = 1 Da)"),
    "eps_0": ("epsilon_0", "F/m", "vacuum electric permittivity"),
    "mu_0": ("mu_0", "N/A**2", "vacuum magnetic permeability"),
    "F": ("Faraday constant", "C/mol", "Faraday constant"),
    "a_0": ("Bohr radius", "m", "Bohr radius"),
    "R_inf": ("Rydberg constant", "1/m", "Rydberg constant (as wavenumber)"),
    "E_h": ("Hartree energy", "J", "Hartree energy"),
    "g_n": ("g", "m/s**2", "standard acceleration of gravity"),
    "p_atm": ("atm", "Pa", "standard atmosphere, 101325 Pa"),
    "p_std": ("bar", "Pa", "standard pressure 1 bar = 1e5 Pa"),
    "sigma_SB": ("Stefan-Boltzmann constant", "W/(m**2*K**4)", "Stefan-Boltzmann constant"),
    "mu_B": ("Bohr magneton", "J/T", "Bohr magneton"),
    "mu_N": ("nuclear magneton", "J/T", "nuclear magneton"),
    "g_e": ("electron g factor", "", "electron g-factor (negative, -2.002...)"),
    "gamma_p": ("proton gyromag. ratio", "1/(s*T)", "proton gyromagnetic ratio"),
    "alpha": ("fine-structure constant", "", "fine-structure constant"),
    "G": ("G", "m**3/(kg*s**2)", "Newtonian constant of gravitation"),
    "b_Wien": ("Wien wavelength displacement law constant", "m*K", "Wien displacement constant"),
    "V_m_STP": ("molar volume of ideal gas (273.15 K, 100 kPa)", "m**3/mol", "molar volume of ideal gas at 273.15 K, 1 bar"),
    "eV": ("eV", "J", "electron volt in joules"),
    "cal": ("calorie", "J", "thermochemical calorie, 4.184 J"),
    "T_0": (None, "K", "zero of the Celsius scale, 273.15 K"),
    "m_He4": (None, "u", "mass of a 4He atom, 4.002602 u"),
}
_LITERALS = {"T_0": 273.15, "m_He4": 4.002602}


_CONST_ALIASES = {
    "gas constant": "R", "molar gas constant": "R", "universal gas constant": "R", "ideal gas constant": "R",
    "k": "k_B", "kb": "k_B", "k_b": "k_B", "boltzmann": "k_B", "boltzmann constant": "k_B",
    "na": "N_A", "n_a": "N_A", "avogadro": "N_A", "avogadro constant": "N_A", "avogadro's number": "N_A", "avogadro number": "N_A", "l": "N_A",
    "planck": "h", "planck constant": "h", "planck's constant": "h", "h_bar": "hbar", "ħ": "hbar", "reduced planck constant": "hbar",
    "speed of light": "c", "c_0": "c", "elementary charge": "e", "electron charge": "e", "q_e": "e",
    "electron mass": "m_e", "me": "m_e", "proton mass": "m_p", "mp": "m_p", "neutron mass": "m_n", "mn": "m_n",
    "u": "m_u", "amu": "m_u", "atomic mass unit": "m_u", "atomic mass constant": "m_u", "dalton": "m_u",
    "epsilon_0": "eps_0", "epsilon0": "eps_0", "eps0": "eps_0", "ε0": "eps_0", "ε_0": "eps_0", "vacuum permittivity": "eps_0",
    "permittivity of free space": "eps_0", "mu0": "mu_0", "μ0": "mu_0", "μ_0": "mu_0", "vacuum permeability": "mu_0",
    "faraday": "F", "faraday constant": "F", "bohr radius": "a_0", "a0": "a_0", "rydberg": "R_inf", "rydberg constant": "R_inf",
    "r_h": "R_inf", "r_inf": "R_inf", "r_infinity": "R_inf", "hartree": "E_h", "hartree energy": "E_h", "eh": "E_h",
    "g": "g_n", "g0": "g_n", "standard gravity": "g_n", "acceleration of gravity": "g_n", "gravitational acceleration": "g_n",
    "atm": "p_atm", "standard atmosphere": "p_atm", "p0": "p_atm", "standard pressure": "p_std", "bar": "p_std", "p_bar": "p_std",
    "sigma": "sigma_SB", "stefan-boltzmann constant": "sigma_SB", "stefan boltzmann constant": "sigma_SB",
    "bohr magneton": "mu_B", "mub": "mu_B", "mu_b": "mu_B", "nuclear magneton": "mu_N", "mun": "mu_N",
    "electron g factor": "g_e", "electron g-factor": "g_e", "ge": "g_e", "proton gyromagnetic ratio": "gamma_p",
    "fine structure constant": "alpha", "fine-structure constant": "alpha", "gravitational constant": "G",
    "wien": "b_Wien", "wien constant": "b_Wien", "wien displacement constant": "b_Wien", "electronvolt": "eV", "electron volt": "eV",
    "calorie": "cal", "273.15": "T_0", "t0": "T_0", "celsius offset": "T_0",
}


def canonical_constant(name: str) -> str | None:
    """Map a model-written constant name to a catalogue key (exact, case-insensitive, or alias)."""
    if name is None:
        return None
    n = str(name).strip()
    if n in CONSTANTS:
        return n
    low = n.lower().replace("\\", "")
    for k in CONSTANTS:
        if k.lower() == low:
            return k
    if low in _CONST_ALIASES:
        return _CONST_ALIASES[low]
    for k, (_, _, desc) in CONSTANTS.items():
        if low == desc.lower() or low == desc.lower().split(" (")[0] or low == desc.lower().split(",")[0]:
            return k
    return None


def constant_value(name: str) -> tuple[float, str]:
    """Trusted numeric value and pint unit of a catalogue constant."""
    import scipy.constants as C
    if name not in CONSTANTS:
        raise KeyError(name)
    key, unit, _ = CONSTANTS[name]
    if key is None:
        return _LITERALS[name], unit
    if hasattr(C, key):
        return float(getattr(C, key)), unit
    return float(C.physical_constants[key][0]), unit


def constants_catalogue_text() -> str:
    return "\n".join(f"  {n}: {d}" for n, (_, _, d) in CONSTANTS.items())


# ------------------------------------------------------------------ trusted sources: units
_UNIT_ALIASES = {
    "kj": "kJ", "kpa": "kPa", "mpa": "MPa", "gpa": "GPa", "ghz": "GHz", "mhz": "MHz", "khz": "kHz", "hz": "Hz",
    "kcal": "kcal", "cal": "cal", "atm": "atm", "bar": "bar", "torr": "torr", "mmhg": "mmHg", "pa": "Pa",
    "ev": "eV", "kev": "keV", "mev": "MeV", "d": "debye", "debye": "debye", "u": "amu", "da": "dalton", "amu": "amu",
    "l": "L", "ml": "mL", "dm": "dm", "cm": "cm", "mm": "mm", "nm": "nm", "pm": "pm", "um": "um", "m": "m", "km": "km",
    "in": "inch", "ft": "foot", "lb": "lb", "g": "g", "kg": "kg", "mg": "mg", "ug": "ug",
    "s": "s", "min": "min", "h": "hour", "hr": "hour", "day": "day", "yr": "year", "year": "year",
    "mol": "mol", "mmol": "mmol", "k": "K", "j": "J", "mj": "mJ", "uj": "uJ", "n": "N", "w": "W", "v": "V", "mv": "mV",
    "t": "T", "ut": "uT", "mt": "mT", "a": "A", "c": "C", "f": "F", "ohm": "ohm", "rad": "rad", "sr": "sr",
    "degc": "degC", "degf": "degF", "deg": "degree", "degree": "degree", "degrees": "degree",
    "percent": "percent", "%": "percent", "ppm": "ppm", "photon": "photon", "photons": "photon",
    "electron": "electron", "electrons": "electron", "particle": "particle", "particles": "particle",
    "molecule": "molecule", "molecules": "molecule", "atom": "atom", "atoms": "atom", "ion": "ion",
    "a-particle": "particle", "alpha-particle": "particle", "angstrom": "angstrom", "å": "angstrom", "a°": "angstrom",
    "hartree": "hartree", "bohr": "bohr", "ry": "rydberg", "wb": "Wb", "cd": "cd",
}
COUNT_UNITS = ("photon", "electron", "particle", "molecule", "atom", "ion")  # dimensionless counting units
REGISTRY_DEFS = [f"{c} = [] = {c}s" for c in COUNT_UNITS]


def latex_unit_to_pint(s: str) -> str:
    """'\\mathrm{kJ} \\mathrm{~mol}^{-1}' -> 'kJ * mol**-1'. Empty -> '' (dimensionless)."""
    if s is None:
        return ""
    t = s.replace("$", " ").replace("~", " ").replace("\\,", " ").replace("\\!", "")
    t = re.sub(r"\\(?:mathrm|text|mathbf|operatorname|rm)\s*\{([^{}]*)\}", r" \1 ", t)
    t = re.sub(r"\\text\s*\{([^{}]*)\}", r" \1 ", t)
    t = t.replace("\\mu", "u").replace("µ", "u").replace("μ", "u")
    t = re.sub(r"\^\s*\{\s*\\circ\s*\}|\{\s*\\circ\s*\}|\\circ|°", " deg ", t)
    t = t.replace("\\cdot", " ").replace("·", " ").replace("\\alpha", "alpha").replace("\\%", "%")
    t = t.replace("{", " ").replace("}", " ").replace(",", " ")
    t = re.sub(r"alpha\s*-?\s*particle", "particle", t)
    t = re.sub(r"\bJK\b", "J K", t)
    t = re.sub(r"\bu\s+(?=[A-Za-z]\b)", "u", t)   # '\mu T' -> 'uT' 
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return ""
    # split on '/' into numerator / denominator groups
    num, den = t, ""
    if "/" in t:
        num, den = t.split("/", 1)
    def toks(part: str, sign: int) -> list[str]:
        out = []
        for m in re.finditer(r"([A-Za-z%°Åå][A-Za-z\-°]*)\s*(?:\^\s*(-?\s*\d+))?", part):
            name, exp = m.group(1), m.group(2)
            e = int(exp.replace(" ", "")) if exp else 1
            e *= sign
            low = name.lower()
            if low == "deg":
                # look-ahead handled by caller: 'deg C' -> degC
                out.append(("deg", e))
                continue
            out.append((_UNIT_ALIASES.get(low, name), e))
        return out
    tk = toks(num, 1) + toks(den, -1)
    merged: list[tuple[str, int]] = []
    i = 0
    while i < len(tk):
        n, e = tk[i]
        if n == "deg" and i + 1 < len(tk) and tk[i + 1][0] in ("C", "F"):
            merged.append(("degC" if tk[i + 1][0] == "C" else "degF", e))
            i += 2
            continue
        if n == "deg" and i + 1 < len(tk) and tk[i + 1][0] == "N":   # '°N': a made-up temperature scale -> pure number
            i += 2
            continue
        if n == "deg":
            merged.append(("degree", e))
        else:
            merged.append((n, e))
        i += 1
    # 'J K K^-1' typo in SciBench -> J ; handled generically by pint simplification later
    parts = []
    for n, e in merged:
        parts.append(n if e == 1 else f"{n}**{e}")
    return " * ".join(parts)


# ------------------------------------------------------------------ sign conventions (trusted source: IUPAC)
# The textbook convention (Atkins; IUPAC Green Book): w is the work done ON the system, q the heat
# supplied TO the system; both negative when the system does work / releases heat.
SIGN_KINDS = {
    "work_on_system": 1, "work_by_system": -1,
    "heat_absorbed": 1, "heat_released": -1,
    # v3 kinds: the sign rule is restricted to pressure-volume (expansion) work, so that "maximum non-expansion
    # work obtained" or "work needed" questions, whose sign the textbook reports as a positive amount, are not flipped
    "pV_work_on_system": 1, "pV_work_by_system": -1,
    "other": 1,
}


@dataclass
class Structure:
    target_expr: str
    target_unit: str
    kind: str = "other"
    given: list[dict] = field(default_factory=list)
    constants: list[dict] = field(default_factory=list)
    substances: list[dict] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)
    estimate: float | None = None
    model_final: float | None = None
    raw: dict = field(default_factory=dict)
    declared_unit: str = ""      # the unit the model wrote for the target (kept for the soft unit policy)

    @classmethod
    def from_json(cls, d: dict) -> "Structure":
        if not isinstance(d, dict):
            raise ValueError("structure is not an object")
        tgt = d.get("target") or {}
        if not isinstance(tgt, dict) or not tgt.get("expr"):
            raise ValueError("missing target.expr")
        def num(x):
            try:
                return float(x) if x is not None and x != "" else None
            except (TypeError, ValueError):
                return None
        st = cls(str(tgt["expr"]), str(tgt.get("unit") or ""), str(tgt.get("kind") or "other"),
                 list(d.get("given") or []), list(d.get("constants") or []), list(d.get("substances") or []),
                 list(d.get("steps") or []), num(d.get("estimate")), num(d.get("model_final")), d,
                 str(tgt.get("unit") or ""))
        for g in st.given:
            if not isinstance(g, dict) or "symbol" not in g or "value" not in g:
                raise ValueError("bad given entry")
        for s in st.steps:
            if not isinstance(s, dict) or "symbol" not in s or "expr" not in s:
                raise ValueError("bad step entry")
        return st

    def unknown_constants(self) -> list[str]:
        return [str(c.get("name")) for c in self.constants if canonical_constant(c.get("name")) is None]


_NS_NAMES = {"np", "math", "pi", "e_math", "Q", "u", "exp", "log", "ln", "log10", "log2", "sqrt", "sin", "cos", "tan",
             "asin", "acos", "atan", "arcsin", "arccos", "arctan", "atan2", "sinh", "cosh", "tanh", "abs", "min", "max",
             "sum", "factorial", "floor", "ceil", "round", "pow", "range", "len", "float", "int", "to", "magnitude", "m",
             "degrees", "radians", "inf", "erf", "erfc", "gamma", "expm1", "sorted", "list", "integrate", "nsolve", "nsum",
             "deriv", "eigvals", "minimize", "maximize", "x", "n", "r", "t", "y", "theta", "phi"}


def autofill_constants(st: Structure) -> list[str]:
    """Trusted-source auto-fill: identifiers used in expressions that are neither defined symbols nor functions
    but are catalogue constant names (or aliases) are added to `constants`. Returns the names added."""
    defined = {str(g.get("symbol")) for g in st.given} | {str(x.get("symbol")) for x in st.steps} | \
        {str(x.get("symbol") or x.get("name")) for x in st.constants} | \
        {str(x.get("symbol") or f"M_{x.get('formula')}") for x in st.substances}
    added = []
    for expr in [x.get("expr", "") for x in st.steps] + [st.target_expr]:
        for ident in re.findall(r"(?<![\w.'\"])[A-Za-z_][A-Za-z0-9_]*(?![\w'\"])", str(expr)):
            if ident in defined or ident in _NS_NAMES or ident in added:
                continue
            canon = canonical_constant(ident)
            if canon is not None and ident not in ("e_math",):
                st.constants.append({"symbol": ident, "name": canon, "autofilled": True})
                added.append(ident)
    return added


_PRELUDE = r'''
import json, math, sys
import numpy as np
import pint, periodictable
u = pint.UnitRegistry(cache_folder=None)
for _d in %(defs)s:
    u.define(_d)
Q = u.Quantity
# conversions a chemist takes for granted: wavenumber <-> energy <-> frequency (pint's spectroscopy context)
# and energy per mole <-> energy per particle (Avogadro constant)
_molar = pint.Context("molar")
_molar.add_transformation("[energy] / [substance]", "[energy]", lambda ureg, x: x / ureg.Quantity(6.02214076e23, "1/mol"))
_molar.add_transformation("[energy]", "[energy] / [substance]", lambda ureg, x: x * ureg.Quantity(6.02214076e23, "1/mol"))
u.add_context(_molar)
u.enable_contexts("sp", "molar")
_PSEUDO_SUBSTANCES = {"air": 28.9647}   # g/mol, dry air (ISO 2533)
def _formula_mass(f):
    f = str(f).strip()
    if f.lower() in _PSEUDO_SUBSTANCES:
        return _PSEUDO_SUBSTANCES[f.lower()]
    import re as _re   # isotope spellings: [35Cl], ^35Cl, 35Cl, Cl-35 -> Cl[35]
    if not _re.match(r"^\^?\d+[A-Z]", f):   # a leading number is a mass number, not a count
        try:
            return periodictable.formula(f).mass
        except Exception:
            pass
    f = _re.sub(r"\[(\d+)([A-Z][a-z]?)\]", r"\2[\1]", f)
    f = _re.sub(r"(?<![A-Za-z\]\)\d])\^?(\d+)([A-Z][a-z]?)", r"\2[\1]", f)
    f = _re.sub(r"([A-Z][a-z]?)-(\d+)", r"\1[\2]", f)
    return periodictable.formula(f).mass
def _factorial(x):
    return math.factorial(int(round(float(getattr(x, "magnitude", x)))))
def _unit(s):
    s = (s or "").strip()
    if s in ("", "1", "dimensionless", "none", "None", "-"):
        return u.dimensionless
    return u.parse_units(s)
def _q(v, unit):
    un = _unit(unit)
    if str(un) in ("degree_Celsius", "degree_Fahrenheit"):
        return Q(v, un).to("K")
    return Q(v, un)
ns = {"np": np, "math": math, "pi": math.pi, "e_math": math.e, "Q": Q, "u": u,
      "exp": np.exp, "log": np.log, "ln": np.log, "log10": np.log10, "log2": np.log2, "sqrt": np.sqrt,
      "sin": np.sin, "cos": np.cos, "tan": np.tan, "asin": np.arcsin, "acos": np.arccos, "atan": np.arctan,
      "arcsin": np.arcsin, "arccos": np.arccos, "arctan": np.arctan, "atan2": np.arctan2,
      "sinh": np.sinh, "cosh": np.cosh, "tanh": np.tanh, "abs": abs, "min": min, "max": max, "sum": sum,
      "factorial": _factorial, "floor": math.floor, "ceil": math.ceil, "round": round, "pow": pow,
      "degrees": (lambda x: Q(float(np.degrees(getattr(x, "magnitude", x))), "degree")), "radians": np.radians,
      "range": range, "len": len, "float": float, "int": int, "inf": math.inf, "sorted": sorted, "list": list,
      "expm1": np.expm1}
import scipy.special as _sps, scipy.integrate as _spi, scipy.optimize as _spo
def _dimless(f):
    def g(x):
        x = getattr(x, "magnitude", x) if getattr(x, "dimensionless", True) else x.to("dimensionless").magnitude
        return float(f(x))
    return g
ns.update({"erf": _dimless(_sps.erf), "erfc": _dimless(_sps.erfc), "gamma": _dimless(_sps.gamma)})
# ---- typed numeric operators: the integrand / equation is an expression string over the structure's symbols plus
# ---- one bound variable; units are carried by evaluating the expression once with pint and then stripping to that unit.
def _asq(v):
    return v if isinstance(v, Q) else Q(float(v), "dimensionless")
def _var_unit(*bounds):
    for b in bounds:
        if isinstance(b, Q) and not b.dimensionless:
            return b.units
    return u.dimensionless
def _fn(expr, var, unit_x):
    code = compile(str(expr).replace("^", "**"), "<%%s>" %% var, "eval")
    def f(xm):
        loc = dict(ns); loc[var] = Q(float(xm), unit_x)
        return eval(code, {"__builtins__": {}}, loc)
    return f
def _mag_in(val, unit_f):
    val = _asq(val)
    return float(val.to(unit_f).magnitude)
def integrate(expr, var, lo, hi):
    """Definite integral of expr over var from lo to hi (bounds carry the variable's unit; inf allowed)."""
    unit_x = _var_unit(lo, hi); f = _fn(expr, var, unit_x)
    a = float(_asq(lo).to(unit_x).magnitude) if isinstance(lo, Q) else float(lo)
    b = float(_asq(hi).to(unit_x).magnitude) if isinstance(hi, Q) else float(hi)
    probe = a + 0.37 * (b - a) if math.isfinite(a) and math.isfinite(b) else (a + 1.0 if math.isfinite(a) else (b - 1.0 if math.isfinite(b) else 0.5))
    unit_f = _asq(f(probe)).units
    val, _err = _spi.quad(lambda xm: _mag_in(f(xm), unit_f), a, b, limit=200)
    return Q(val, unit_f) * Q(1.0, unit_x)
def nsolve(expr, var, x0, x1=None):
    """Root of expr == 0 (or 'lhs = rhs') in var, starting at x0 (or bracketed by x0, x1); the unit of var is x0's."""
    e = str(expr)
    if "=" in e and "==" not in e and "<=" not in e and ">=" not in e:
        lhs, rhs = e.split("=", 1); e = "(%%s) - (%%s)" %% (lhs, rhs)
    unit_x = _var_unit(x0, x1); f = _fn(e, var, unit_x)
    a = float(_asq(x0).to(unit_x).magnitude) if isinstance(x0, Q) else float(x0)
    unit_f = _asq(f(a)).units
    g = lambda xm: _mag_in(f(xm), unit_f)
    if x1 is not None:
        b = float(_asq(x1).to(unit_x).magnitude) if isinstance(x1, Q) else float(x1)
        root = _spo.brentq(g, a, b, maxiter=500)
    else:
        sol = _spo.fsolve(lambda v: g(v[0]), [a], xtol=1e-12, full_output=True)
        if sol[2] != 1:
            raise ValueError("nsolve did not converge: %%s" %% sol[3])
        root = float(sol[0][0])
    return Q(root, unit_x)
def nsum(expr, var, n0, n1):
    """Sum of expr over integer var from n0 to n1 (n1 may be inf: stops when 1e4 consecutive terms are below 1e-14 relative)."""
    f = _fn(expr, var, u.dimensionless)
    n0 = int(round(float(getattr(n0, "magnitude", n0)))); hi = float(getattr(n1, "magnitude", n1))
    total = None; k = n0; small = 0
    while k <= hi and k - n0 < 2_000_000:
        try:
            term = _asq(f(k))
        except (OverflowError, ZeroDivisionError, FloatingPointError):
            if total is not None and small > 0:
                break
            raise
        total = term if total is None else total + term
        if not math.isfinite(hi):
            if abs(float(term.magnitude)) <= 1e-15 * max(abs(float(total.magnitude)), 1e-300):
                small += 1
                if small >= 50:
                    break
            else:
                small = 0
        k += 1
    return total
def deriv(expr, var, at):
    """Numerical derivative d(expr)/d(var) at the point `at` (central difference)."""
    unit_x = _var_unit(at); f = _fn(expr, var, unit_x)
    a = float(_asq(at).to(unit_x).magnitude) if isinstance(at, Q) else float(at)
    h = 1e-6 * max(abs(a), 1.0); unit_f = _asq(f(a)).units
    d = (_mag_in(f(a + h), unit_f) - _mag_in(f(a - h), unit_f)) / (2 * h)
    return Q(d, unit_f) / Q(1.0, unit_x)
def eigvals(M):
    """Eigenvalues (ascending) of a square matrix given as nested lists of numbers or quantities of one unit."""
    rows = [list(r) for r in M]
    unit_m = next((x.units for r in rows for x in r if isinstance(x, Q) and not x.dimensionless), u.dimensionless)
    A = np.array([[_mag_in(x, unit_m) for x in r] for r in rows], dtype=float)
    w = np.linalg.eigvalsh(A) if np.allclose(A, A.T) else np.sort_complex(np.linalg.eigvals(A)).real
    return [Q(float(x), unit_m) for x in np.sort(w)]
def minimize(expr, var, x0):
    """Location of a local minimum of expr in var, starting at x0."""
    unit_x = _var_unit(x0); f = _fn(expr, var, unit_x)
    a = float(_asq(x0).to(unit_x).magnitude) if isinstance(x0, Q) else float(x0)
    unit_f = _asq(f(a)).units
    r = _spo.minimize_scalar(lambda xm: _mag_in(f(xm), unit_f), bracket=(a * 0.5 if a else -1.0, a if a else 0.0, a * 1.5 if a else 1.0))
    return Q(float(r.x), unit_x)
def maximize(expr, var, x0):
    return minimize("-(%%s)" %% expr, var, x0)
ns.update({"integrate": integrate, "nsolve": nsolve, "nsum": nsum, "deriv": deriv, "eigvals": eigvals,
           "minimize": minimize, "maximize": maximize})
out = {"ok": False}
def fail(kind, msg):
    out["error"] = kind; out["message"] = str(msg)[:400]
    print(json.dumps(out)); sys.exit(0)
'''

_BODY = r'''
try:
    for _g in GIVEN:
        try:
            ns[_g["symbol"]] = _q(float(_g["value"]), _g.get("unit"))
        except pint.errors.UndefinedUnitError as _e:
            fail("unknown_unit", "given %s: unknown unit %r" % (_g["symbol"], _g.get("unit")))
        except Exception as _e:
            fail("bad_given", "given %s: %s" % (_g["symbol"], _e))
    for _c in CONSTS:
        ns[_c["symbol"]] = _q(float(_c["value"]), _c["unit"])
    for _s in SUBS:
        if _s.get("value") is not None:
            ns[_s["symbol"]] = Q(float(_s["value"]), "g/mol")
        else:
            try:
                ns[_s["symbol"]] = Q(_formula_mass(_s["formula"]), "g/mol")
            except Exception as _e:
                fail("bad_formula", "substance %s: cannot parse formula %r" % (_s["symbol"], _s.get("formula")))
    for _st in STEPS:
        try:
            ns[_st["symbol"]] = eval(compile(str(_st["expr"]), "<step %s>" % _st["symbol"], "eval"), {"__builtins__": {}}, ns)
        except NameError as _e:
            fail("undefined_symbol", "step %s = %s: %s" % (_st["symbol"], _st["expr"], _e))
        except pint.errors.DimensionalityError as _e:
            fail("dimension_in_step", "step %s = %s: %s" % (_st["symbol"], _st["expr"], _e))
        except pint.errors.OffsetUnitCalculusError as _e:
            fail("offset_unit", "step %s = %s: %s (give temperatures in K)" % (_st["symbol"], _st["expr"], _e))
        except pint.errors.UndefinedUnitError as _e:
            fail("unknown_unit", "step %s = %s: %s" % (_st["symbol"], _st["expr"], _e))
        except Exception as _e:
            fail("eval_error", "step %s = %s: %s: %s" % (_st["symbol"], _st["expr"], type(_e).__name__, _e))
    try:
        res = eval(compile(TARGET, "<target>", "eval"), {"__builtins__": {}}, ns)
    except NameError as _e:
        fail("undefined_symbol", "target %s: %s" % (TARGET, _e))
    except Exception as _e:
        fail("eval_error", "target %s: %s: %s" % (TARGET, type(_e).__name__, _e))
    if not isinstance(res, Q):
        res = Q(res, "dimensionless")
    try:
        _want = _unit(UNIT)
    except pint.errors.UndefinedUnitError as _e:
        fail("unknown_unit", "requested unit %r: %s" % (UNIT, _e))
    out["dims"] = str(res.dimensionality)
    out["units_raw"] = str(res.units)
    out["unit_policy"] = "requested"
    conv = None
    if str(_want) == "degree":
        # an angle: radians convert; a bare number is taken as already in degrees
        if str(res.units) == "degree":
            conv = res
        elif str(res.units) == "radian":
            # an explicit 180/pi factor means the magnitude is already in degrees (pint keeps 'radian')
            conv = Q(float(res.magnitude), "degree") if "180" in (TARGET + " ".join(x["expr"] for x in STEPS)) else res.to("degree")
        elif res.dimensionless:
            conv = Q(float(res.to("dimensionless").magnitude), "degree")
    if conv is None:
        try:
            conv = res.to(_want)
        except pint.errors.DimensionalityError as _e:
            try:   # counting units (photon, molecule...) are dimensionless: retry after stripping them
                conv = res.to_base_units().to(_want)
            except Exception:
                conv = None
    if conv is None:
        # The dataset's requested unit contradicts the result; if the result is consistent with the unit the
        # model itself declared for the target, report in that unit and flag it (soft check, audited).
        try:
            _decl = _unit(DECL)
            conv = res.to(_decl)
            out["unit_policy"] = "declared"
            out["declared_unit"] = str(_decl)
        except Exception:
            fail("dimension_mismatch", "result has dimensions [%s] (units %s) but the requested unit %r has dimensions [%s]" % (res.dimensionality, res.units, UNIT, _want.dimensionality))
    _v = conv.magnitude
    if hasattr(_v, "shape") and getattr(_v, "size", 1) != 1:
        fail("not_scalar", "result is an array of shape %s" % (getattr(_v, "shape"),))
    _v = float(np.asarray(_v).reshape(-1)[0]) if hasattr(_v, "shape") else float(_v)
    if not math.isfinite(_v):
        fail("non_finite", "result is %r" % _v)
    out.update(ok=True, value=_v)
    print(json.dumps(out))
except SystemExit:
    raise
except Exception as _e:
    fail("internal", "%s: %s" % (type(_e).__name__, _e))
'''


_KW = {k for k in __import__("keyword").kwlist} | {"print", "eval", "exec", "input", "open"}


def _sanitize_symbol(sym: str) -> str:
    sym = re.sub(r"[^0-9A-Za-z_]", "_", str(sym).strip())
    if not sym or sym[0].isdigit():
        sym = "_" + sym
    return sym + "_" if sym in _KW else sym


def _sanitize_expr(expr: str) -> str:
    """Model expressions: '^' means power; Python keywords used as symbols (lambda, in, ...) get a trailing '_'."""
    e = str(expr).replace("^", "**")
    for kw in _KW:
        e = re.sub(rf"(?<![\w.]){kw}(?![\w(])" if kw not in ("print", "eval", "exec", "input", "open") else rf"(?<![\w.]){kw}(?!\w)", kw + "_", e)
    return e


def compile_program(st: Structure, use_model_values: bool = False) -> str:
    """Deterministic program that evaluates the structure. Only `steps`/`target` expressions are model text,
    and they are evaluated inside the sandbox; constants and molar masses are injected from trusted sources
    (or, for the ablation, from the model's `model_value` fields)."""
    consts = []
    for c in st.constants:
        name = canonical_constant(c.get("name")) or str(c.get("name", ""))
        sym = str(c.get("symbol") or name)
        if use_model_values:
            mv = c.get("model_value")
            unit = c.get("unit") or (CONSTANTS[name][1] if name in CONSTANTS else "")
            if mv is None:
                continue
            consts.append({"symbol": sym, "value": float(mv), "unit": unit})
        else:
            if name not in CONSTANTS:
                continue  # reported as unknown_constant by check_result before running
            v, unit = constant_value(name)
            consts.append({"symbol": sym, "value": v, "unit": unit})
    subs = []
    for s in st.substances:
        sym = str(s.get("symbol") or f"M_{s.get('formula')}")
        if use_model_values:
            mv = s.get("model_value")
            subs.append({"symbol": sym, "formula": str(s.get("formula") or ""), "value": float(mv) if mv is not None else None})
        else:
            subs.append({"symbol": sym, "formula": str(s.get("formula") or ""), "value": None})
    given = [{"symbol": _sanitize_symbol(g["symbol"]), "value": g["value"], "unit": g.get("unit") or ""} for g in st.given]
    steps = [{"symbol": _sanitize_symbol(s["symbol"]), "expr": _sanitize_expr(s["expr"])} for s in st.steps]
    for c in consts:
        c["symbol"] = _sanitize_symbol(c["symbol"])
    for x in subs:
        x["symbol"] = _sanitize_symbol(x["symbol"])
    head = _PRELUDE % {"defs": json.dumps(REGISTRY_DEFS)}
    def lit(x):  # embed as a JSON string literal and decode inside the program (null/true/false safe)
        return f"json.loads({json.dumps(json.dumps(x))})"
    data = (f"GIVEN = {lit(given)}\nCONSTS = {lit(consts)}\nSUBS = {lit(subs)}\n"
            f"STEPS = {lit(steps)}\nTARGET = {lit(_sanitize_expr(st.target_expr))}\nUNIT = {lit(st.target_unit)}\n"
            f"DECL = {lit(st.declared_unit)}\n")
    return head + data + _BODY


def parse_program_output(stdout: str) -> dict:
    for line in reversed((stdout or "").strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return {"ok": False, "error": "no_output", "message": "program printed no result"}


@dataclass
class Verdict:
    value: float | None            # final value after sign normalisation, in the requested unit
    raw_value: float | None        # as evaluated, before the sign rule
    sign_flipped: bool
    failures: list[str]            # names of failed exact checks
    messages: list[str]
    program: dict                  # parsed sandbox output


def check_result(st: Structure, prog_out: dict, *, independent: float | None = None,
                 apply_sign_rule: bool = True, magnitude_decades: float = 2.0, cross_tol: float = 0.05) -> Verdict:
    """Exact checks. `independent` is an answer obtained by an independent route (the model's estimate or a
    chain-of-thought answer); a disagreement beyond `cross_tol` (or `magnitude_decades` for the in-structure
    estimate) is flagged as 'cross' / 'magnitude' but does not change the value."""
    failures, msgs = [], []
    unk = st.unknown_constants()
    if unk:
        failures.append("unknown_constant")
        msgs.append(f"constants not in the catalogue: {unk}; use only catalogue names or give the value as a 'given' with its source")
    if not prog_out.get("ok"):
        failures.append(prog_out.get("error", "eval_error"))
        msgs.append(prog_out.get("message", ""))
        return Verdict(None, None, False, failures, msgs, prog_out)
    raw = float(prog_out["value"])
    if prog_out.get("unit_policy") == "declared":
        failures.append("requested_unit_inconsistent")
        msgs.append(f"the requested unit {st.target_unit!r} does not match the result's dimension; reported in the declared unit {prog_out.get('declared_unit')}")
    sign = SIGN_KINDS.get(st.kind, 1) if apply_sign_rule else 1
    val = raw * sign
    if st.estimate is not None and st.estimate != 0 and val != 0:
        if abs(math.log10(abs(val) / abs(st.estimate))) >= magnitude_decades:
            failures.append("magnitude")
            msgs.append(f"the evaluated value {val:.4g} {st.target_unit} differs from your own estimate {st.estimate:.4g} by "
                        f"{abs(math.log10(abs(val)/abs(st.estimate))):.1f} orders of magnitude; re-check the units of the givens and the equations")
    if independent is not None and math.isfinite(independent):
        if independent == 0 or val == 0:
            agree = independent == val
        else:
            agree = math.isclose(val, independent, rel_tol=cross_tol) or (
                st.kind in SIGN_KINDS and st.kind != "other" and math.isclose(-val, independent, rel_tol=cross_tol))
        if not agree:
            failures.append("cross")
            msgs.append(f"an independent chain-of-thought solution obtained {independent:.4g} {st.target_unit} while the structure "
                        f"evaluates to {val:.4g} {st.target_unit}; decide which structure is right and correct it")
    return Verdict(val, raw, sign == -1, failures, msgs, prog_out)
