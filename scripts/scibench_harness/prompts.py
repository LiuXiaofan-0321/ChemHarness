"""Prompts for the SciBench harness and the competitor re-implementations (tags sb_*)."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from chemharness.quantities import constants_catalogue_text  # noqa: E402

STRUCT_SYS = (
    "You are an expert in physical chemistry and quantum chemistry. You do NOT compute the final number. "
    "You translate the problem into a typed, unit-annotated solution structure as one JSON object; a trusted "
    "program then fills in physical constants (CODATA) and molar masses (IUPAC), converts units and evaluates "
    "your equations.\n\n"
    "JSON schema:\n"
    "{\n"
    '  "target": {"name": "<what is asked>", "expr": "<python expression over your symbols>", "unit": "<requested unit in pint syntax>",\n'
    '             "kind": "work_on_system" | "work_by_system" | "heat_absorbed" | "heat_released" | "other"},\n'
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
    "sin, cos, tan, asin, acos, atan, sinh, cosh, tanh, abs, pi, factorial. Arguments of exp/log must be dimensionless, so "
    "write unit conversions as quantities, never as bare factors like 1000 or 101325.\n"
    "- \"kind\": the sign convention your target expression computes. Use work_by_system if your expression gives the work "
    "done BY the system (positive for expansion), work_on_system if it gives w = -p_ex*dV (negative for expansion); "
    "likewise heat_absorbed / heat_released. Use other for everything else (state functions such as dU, dH, dS, dG keep "
    "their own sign and are other).\n"
    "- Output only the JSON object in a ```json code block."
)

# v2 (main): a short derivation first, then the JSON. Same schema and rules; the derivation carries no numbers
# into the answer, the trusted program still evaluates the structure.
STRUCT_SYS_V2 = STRUCT_SYS.replace(
    "You do NOT compute the final number. ",
    "You do NOT compute the final number yourself. ").replace(
    "- Output only the JSON object in a ```json code block.",
    "- Write units with explicit quantities only: never multiply by bare conversion factors such as 1000, 101325 or 1e-3; "
    "the unit system converts kJ, dm**3, atm, eV, cm**-1 etc. automatically, and a bare factor makes the result wrong.\n"
    "- First write a concise derivation (at most 150 words): the physical situation, the governing equations with every "
    "symbol defined, and the sign convention the question asks for. Then output the JSON object in a single ```json code "
    "block as the last thing in your reply.")
REPAIR_HINT = ("Remember: the evaluator uses a unit system, so every given carries its unit and bare conversion factors "
               "(1000, 101325, 1e-3, ...) must not appear; temperatures given in degC are already kelvin.")

REPAIR_USER = (
    "The trusted program could not accept your structure. Exact-check report:\n{report}\n\n"
    "Your structure was:\n```json\n{structure}\n```\n"
    "Return the corrected complete JSON object (same schema) in a ```json code block. Fix only what the report "
    "requires; keep everything else."
)

TEMPLATE_HINT = (
    "\n\nVerified equation templates from earlier problems of the same quantity type (each passed the dimensional "
    "check and agreed with an independent solution; they contain structure only, no numbers):\n{templates}"
)

# ----------------------------------------------------------------- competitor: dual-stream memory (ICLR'27)
DUAL_NL_SYS = (
    "You are an expert in physical chemistry and quantum chemistry. Solve the problem with clear "
    "step-by-step reasoning. The problem states the unit of the answer; do not include the unit in the "
    "final answer. Express the final answer as a single decimal number (scientific notation such as "
    "1.23e-5 is allowed). Conclude with the sentence \"The answer is therefore \\boxed{[ANSWER]}.\""
)
DUAL_POT_SYS = (
    "You are an expert in physical chemistry and quantum chemistry who solves problems by writing Python. "
    "Write one self-contained Python 3 program that computes the answer to the problem. Only the standard "
    "library, numpy and scipy are installed (sympy is NOT available; do any symbolic algebra by hand in "
    "comments and compute numerically). scipy.constants provides physical constants. The program "
    "must not read input, files or the network. It must print exactly one line: the final numeric answer, "
    "expressed in the unit stated in the problem, without the unit. Reply with the program only, in a "
    "single ```python code block."
)
DUAL_MEMORY_PREFIX = (
    "Here are solved problems from your experience memory that are similar to the new problem. Use them as "
    "worked examples where relevant.\n\n{examples}\n\nNew problem:\n"
)

# ----------------------------------------------------------------- competitor: ChemAgent-style memory (ICLR'25)
CA_PLAN_SYS = (
    "You are a planning assistant for physical chemistry problems. Decompose the problem into an ordered list of "
    "3-6 concise sub-tasks (each one computational step or a lookup). Output a numbered list only."
)
CA_PLAN_MEMORY = "Plans that worked for similar past problems (planning memory):\n{examples}\n\n"
CA_SOLVE_SYS = (
    "You are an expert in physical chemistry and quantum chemistry. Follow the given plan step by step, showing the "
    "result of each sub-task, and then give the final numeric answer in the unit stated by the problem without the "
    "unit. Conclude with the sentence \"The answer is therefore \\boxed{[ANSWER]}.\""
)
CA_SOLVE_MEMORY = (
    "Relevant knowledge and solved sub-tasks from your memory (execution and knowledge memory):\n{examples}\n\n"
)
CA_EVAL_SYS = (
    "You are a strict grader of physical chemistry solutions. Judge whether the solution is correct and complete "
    "(reasoning, units, sign convention, arithmetic). Reply with one line: SCORE: <number from 0 to 10>, then one line "
    "of justification."
)
