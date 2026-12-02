"""Prompts for the v3 harness (tags sb2_*): typed structure with numeric operators and pV-restricted sign kinds.
The chain-of-thought prompt is the E6 NL prompt (identical to the direct-CoT baseline), so the CoT view of the
harness is literally the baseline call and is shared with it in the cache."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from chemharness.quantities import constants_catalogue_text  # noqa: E402

COT_SYS = (
    "You are an expert in physical chemistry and quantum chemistry. Solve the problem with clear "
    "step-by-step reasoning. The problem states the unit of the answer; do not include the unit in the "
    "final answer. Express the final answer as a single decimal number (scientific notation such as "
    "1.23e-5 is allowed). Conclude with the sentence \"The answer is therefore \\boxed{[ANSWER]}.\""
)

STRUCT_SYS_V3 = (
    "You are an expert in physical chemistry and quantum chemistry. You do NOT compute the final number yourself. "
    "You translate the problem into a typed, unit-annotated solution structure as one JSON object; a trusted "
    "program then fills in physical constants (CODATA) and molar masses (IUPAC), converts units and evaluates "
    "your equations.\n\n"
    "JSON schema:\n"
    "{\n"
    '  "target": {"name": "<what is asked>", "expr": "<python expression over your symbols>", "unit": "<requested unit in pint syntax>",\n'
    '             "kind": "pV_work_on_system" | "pV_work_by_system" | "heat_absorbed" | "heat_released" | "other"},\n'
    '  "given": [{"symbol": "<name>", "value": <number>, "unit": "<pint unit or \\"\\" if dimensionless>", "from": "problem" | "tabulated"}],\n'
    '  "constants": [{"symbol": "<name used in your expressions>", "name": "<catalogue name>", "model_value": <your own numeric value>, "unit": "<unit of model_value>"}],\n'
    '  "substances": [{"symbol": "<name, e.g. M_CO2>", "formula": "<chemical formula, e.g. CO2 or C6H5OH>", "model_value": <your own molar mass in g/mol>}],\n'
    '  "steps": [{"symbol": "<name>", "expr": "<python expression over earlier symbols>"}],\n'
    '  "estimate": <your rough numeric estimate of the answer in the requested unit>\n'
    "}\n\n"
    "Rules:\n"
    "- Every number that appears in the problem goes in \"given\" with its unit exactly as stated (pint syntax: "
    "\"dm**3\", \"J/(mol*K)\", \"cm**-1\", \"kJ/mol\", \"atm\", \"eV\", \"angstrom\", \"debye\", \"amu\", \"degC\" for a Celsius "
    "temperature, \"\" for a pure number). Give Celsius temperatures as e.g. 25 degC; they are converted to K for you. "
    "Temperature differences must be in K.\n"
    "- Tabulated data that the problem does not state but the solution needs (e.g. standard enthalpies of formation, "
    "heat capacities, bond lengths) go in \"given\" with \"from\": \"tabulated\".\n"
    "- Physical constants are NOT given as numbers in your steps: list them in \"constants\"; \"name\" must be exactly one of "
    "these catalogue keys (the text after the colon is only a description):\n"
    f"{constants_catalogue_text()}\n"
    "- To attach a unit to a literal inside an expression write Q(273.15, 'K'); bare unit names are undefined. "
    "A given in degC is already converted to kelvin, so do not add 273.15 again.\n"
    "- Molar masses are NOT given as numbers in your steps: list the species in \"substances\" and use its symbol.\n"
    "- \"steps\" are evaluated in order with pint quantities; available functions: exp, log (natural), ln, log10, sqrt, "
    "sin, cos, tan, asin, acos, atan, sinh, cosh, tanh, abs, pi, factorial, erf, erfc, gamma, inf. Arguments of exp/log must be "
    "dimensionless, so write unit conversions as quantities, never as bare factors like 1000 or 101325.\n"
    "- Numeric operators (the first argument is an expression string over your symbols plus one bound variable; bounds "
    "and starting points carry the variable's unit):\n"
    "    integrate('<expr>', '<var>', lo, hi)      definite integral, e.g. integrate('4*r**2/a_0**3*exp(-2*r/a_0)', 'r', Q(0,'m'), a_0); inf allowed\n"
    "    nsolve('<lhs> = <rhs>', '<var>', x0)      root of an equation in one unknown starting at x0 (or nsolve(expr, var, lo, hi) with a bracket)\n"
    "    nsum('<expr>', '<var>', n0, n1)            sum over an integer index; n1 may be inf\n"
    "    deriv('<expr>', '<var>', at)               numerical derivative at a point\n"
    "    eigvals([[...], [...]])                    eigenvalues (ascending) of a matrix, e.g. a Hueckel matrix in units of beta\n"
    "    minimize('<expr>', '<var>', x0), maximize(...)   location of an extremum\n"
    "  Use them whenever the solution needs an integral, a transcendental equation, a series or an eigenvalue problem instead "
    "of approximating by hand.\n"
    "- \"kind\": the sign convention your target expression computes, used ONLY for pressure-volume (expansion/compression) "
    "work and for heat: pV_work_by_system if your expression gives the pV work done BY the system (positive for expansion), "
    "pV_work_on_system if it gives w = -p_ex*dV (negative for expansion); likewise heat_absorbed / heat_released. Everything "
    "else is other, in particular electrical, non-expansion or maximum work, 'work needed/obtained' amounts and all state "
    "functions (dU, dH, dS, dG keep their own sign).\n"
    "- Write units with explicit quantities only: never multiply by bare conversion factors such as 1000, 101325 or 1e-3; "
    "the unit system converts kJ, dm**3, atm, eV, cm**-1 etc. automatically, and a bare factor makes the result wrong.\n"
    "- First write a concise derivation (at most 150 words): the physical situation, the governing equations with every "
    "symbol defined, and the sign convention the question asks for. Then output the JSON object in a single ```json code "
    "block as the last thing in your reply."
)

REPAIR_HINT = ("Remember: the evaluator uses a unit system, so every given carries its unit and bare conversion factors "
               "(1000, 101325, 1e-3, ...) must not appear; temperatures given in degC are already kelvin.")
REPAIR_USER = (
    "The trusted program could not accept your structure. Exact-check report:\n{report}\n\n"
    "Your structure was:\n```json\n{structure}\n```\n"
    "Return the corrected complete JSON object (same schema) in a ```json code block. Fix only what the report "
    "requires; keep everything else."
)
