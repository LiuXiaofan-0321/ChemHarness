"""Tests for scripts/holdout_v2: the pure-Python protobuf decoder (hand-built byte strings) and the design rules of the
test-B loader (attribute rules, grid search, budget rule) on synthetic inputs. No data file is read."""
from __future__ import annotations

import struct
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "holdout_v2"))
import protodec as P  # noqa: E402

PROTO = ROOT / "scripts" / "holdout_v2" / "reaction.proto"


# ------------------------------------------------------------------------------------------------ a tiny encoder
def varint(v: int) -> bytes:
    if v < 0:
        v += 1 << 64
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def tag(num: int, wt: int) -> bytes:
    return varint((num << 3) | wt)


def f_varint(num, v):
    return tag(num, 0) + varint(v)


def f_len(num, payload: bytes):
    return tag(num, 2) + varint(len(payload)) + payload


def f_str(num, s: str):
    return f_len(num, s.encode())


def f_float(num, x):
    return tag(num, 5) + struct.pack("<f", x)


def f_double(num, x):
    return tag(num, 1) + struct.pack("<d", x)


def zz(v):
    return (v << 1) ^ (v >> 63)


@pytest.fixture(scope="module")
def ord_dec():
    return P.Decoder(P.load_schema(PROTO))


# ------------------------------------------------------------------------------------------------ schema parser
def test_schema_parses_ord_proto():
    s = P.load_schema(PROTO)
    assert s.package == "ord"
    r = s.message("Reaction")
    assert {f.name for f in r.fields.values()} >= {"identifiers", "inputs", "conditions", "outcomes", "reaction_id"}
    inputs = next(f for f in r.fields.values() if f.name == "inputs")
    assert inputs.is_map and inputs.map_key == "string" and inputs.map_value == "ord.ReactionInput"
    comp = s.message("Compound")
    role = next(f for f in comp.fields.values() if f.name == "reaction_role")
    assert role.kind == "enum" and role.type == "ord.ReactionRole.ReactionRoleType"
    sp = s.message("ReactionInput.AdditionSpeed")
    assert next(iter(sp.fields.values())).type == "ord.ReactionInput.AdditionSpeed.AdditionSpeedType"
    pm = s.message("ProductMeasurement")
    assert set(pm.oneofs["value"]) == {"percentage", "float_value", "string_value", "amount"}
    assert s.enums["ord.ProductMeasurement.ProductMeasurementType"].values[3] == "YIELD"


def test_comments_and_strings_are_stripped():
    s = P.Schema('syntax = "proto3"; // x { not a message\n/* message Bogus { int32 a = 1; } */\n'
                 'package p; message M { string s = 1; // trailing\n int32 n = 2; }')
    assert list(s.messages) == ["p.M"]
    assert [f.name for f in s.messages["p.M"].fields.values()] == ["s", "n"]


# ------------------------------------------------------------------------------------------------ wire decoding
def test_varint_and_signed():
    assert P.read_varint(varint(300), 0) == (300, 2)
    assert P._varint_value("int32", P.read_varint(varint(-1), 0)[0]) == -1
    assert len(varint(-1)) == 10
    assert P._varint_value("int64", P.read_varint(varint(-5), 0)[0]) == -5
    assert P._varint_value("sint32", zz(-3)) == -3
    assert P._varint_value("sint64", zz(123456789)) == 123456789
    assert P._varint_value("bool", 1) is True


SMALL = """
syntax = "proto3";
package t;
message Inner { enum Kind { A = 0; B = 1; C = 7; } Kind kind = 1; repeated float xs = 2; repeated int32 ns = 3;
                optional double d = 4; }
message Outer {
  int64 big = 1; sint32 z = 2; fixed64 f64 = 3; sfixed32 s32 = 4; bytes raw = 5; bool flag = 6;
  Inner inner = 7; repeated Inner inners = 8; map<int32, string> names = 9; map<string, Inner> by_key = 10;
  oneof choice { string word = 11; Inner msg = 12; }
  repeated Inner.Kind kinds = 13; uint64 u = 14; int32 neg = 15;
}
"""


def test_small_schema_all_wire_types():
    dec = P.Decoder(P.Schema(SMALL))
    inner = f_varint(1, 7) + f_len(2, struct.pack("<3f", 1.5, -2.0, 0.25)) + f_varint(3, 4) + f_varint(3, -2) + \
        f_double(4, 3.125)
    buf = (f_varint(1, -9000000000) + f_varint(2, zz(-17)) + tag(3, 1) + struct.pack("<Q", 2 ** 40 + 3) +
           tag(4, 5) + struct.pack("<i", -12) + f_len(5, b"\x00\xff") + f_varint(6, 1) + f_len(7, inner) +
           f_len(8, f_varint(1, 1)) + f_len(8, f_varint(1, 99)) +
           f_len(9, f_varint(1, 5) + f_str(2, "five")) + f_len(9, f_varint(1, -1) + f_str(2, "minus")) +
           f_len(10, f_str(1, "k") + f_len(2, f_varint(1, 1))) + f_len(10, f_str(1, "empty")) +
           f_str(11, "w") + f_len(13, varint(0) + varint(7)) + f_varint(13, 1) +
           f_varint(14, 2 ** 63 + 5) + f_varint(15, -2147483648) +
           f_varint(99, 5) + f_len(98, b"abc") + tag(97, 5) + b"\x00\x00\x00\x00")
    m = dec.decode(buf, "Outer")
    assert m["big"] == -9000000000 and m["z"] == -17 and m["f64"] == 2 ** 40 + 3 and m["s32"] == -12
    assert m["raw"] == b"\x00\xff" and m["flag"] is True
    assert m["inner"]["kind"] == "C" and m["inner"]["xs"] == [1.5, -2.0, 0.25] and m["inner"]["ns"] == [4, -2]
    assert m["inner"]["d"] == 3.125
    assert [x.get("kind") for x in m["inners"]] == ["B", 99]                     # unknown enum number kept as int
    assert m["names"] == {5: "five", -1: "minus"}
    assert m["by_key"] == {"k": {"kind": "B"}, "empty": {}}
    assert m["word"] == "w" and "msg" not in m
    assert m["kinds"] == ["A", "C", "B"]                                           # packed then unpacked
    assert m["u"] == 2 ** 63 + 5 and m["neg"] == -2147483648
    assert m["_unknown"] == [99, 98, 97]


def test_oneof_last_member_wins_and_message_merge():
    dec = P.Decoder(P.Schema(SMALL))
    m = dec.decode(f_str(11, "w") + f_len(12, f_varint(1, 1)), "Outer")
    assert "word" not in m and m["msg"] == {"kind": "B"}
    m = dec.decode(f_len(12, f_varint(1, 1)) + f_str(11, "w"), "Outer")
    assert m["word"] == "w" and "msg" not in m
    m = dec.decode(f_len(7, f_varint(1, 1) + f_float(2, 1.0)) + f_len(7, f_float(2, 2.0)), "Outer")
    assert m["inner"] == {"kind": "B", "xs": [1.0, 2.0]}                           # singular sub-message merged


@pytest.mark.parametrize("buf", [b"\x08", b"\x2a\x05ab", b"\x25\x00\x00", b"\x08\x80\x80", b"\x00\x01",
                                 b"\x3a\x02\x08"])
def test_truncated_or_invalid_raises(buf):
    dec = P.Decoder(P.Schema(SMALL))
    with pytest.raises(P.DecodeError):
        dec.decode(buf, "Outer")


def test_wire_type_mismatch_raises():
    dec = P.Decoder(P.Schema(SMALL))
    with pytest.raises(P.DecodeError):
        dec.decode(f_str(1, "not a varint"), "Outer")


def test_ord_reaction_roundtrip(ord_dec):
    """A hand-built ord.Reaction: identifiers, an inputs map with a compound (SMILES, role enum, amount oneof), the
    conditions, and one outcome with a product measurement (percentage value, YIELD type)."""
    ident = f_varint(1, 2) + f_str(3, "CC>>CC")                                   # REACTION_SMILES
    cid = f_varint(1, 2) + f_str(3, "c1ccccc1B(O)O")                              # SMILES
    moles = f_float(1, 1.5) + f_varint(3, 3)                                      # units enum 3
    comp = f_len(1, cid) + f_len(2, f_len(2, moles)) + f_varint(3, 1) + f_varint(4, 1)  # REACTANT, is_limiting
    rin = f_len(1, comp) + f_varint(3, -1)                                        # addition_order = -1 (10 bytes)
    temp = f_len(1, f_len(2, f_float(1, 60.0) + f_varint(3, 1)))                  # setpoint 60 (units 1)
    pct = f_float(1, 42.0)
    meas = f_str(1, "lcms") + f_varint(2, 3) + f_len(8, pct)                      # analysis_key, YIELD, percentage
    prod = f_len(1, cid) + f_varint(2, 1) + f_len(3, meas) + f_varint(7, 8)       # desired, PRODUCT role
    outc = f_len(3, prod) + f_len(4, f_str(1, "lcms") + f_len(2, f_varint(1, 15)))  # analyses map: LCMS
    buf = f_len(1, ident) + f_len(2, f_str(1, "boronic acid") + f_len(2, rin)) + f_len(4, temp) + \
        f_len(8, outc) + f_str(10, "ord-123")
    r = ord_dec.decode(buf, "Reaction")
    assert r["reaction_id"] == "ord-123"
    assert r["identifiers"] == [{"type": "REACTION_SMILES", "value": "CC>>CC"}]
    c = r["inputs"]["boronic acid"]["components"][0]
    assert c["identifiers"][0] == {"type": "SMILES", "value": "c1ccccc1B(O)O"}
    assert c["reaction_role"] == "REACTANT" and c["is_limiting"] is True
    assert c["amount"]["moles"]["value"] == 1.5
    assert r["inputs"]["boronic acid"]["addition_order"] == -1
    assert r["conditions"]["temperature"]["setpoint"]["value"] == 60.0
    p = r["outcomes"][0]["products"][0]
    assert p["is_desired_product"] is True and p["reaction_role"] == "PRODUCT"
    assert p["measurements"][0]["type"] == "YIELD" and p["measurements"][0]["percentage"]["value"] == 42.0
    assert r["outcomes"][0]["analyses"]["lcms"]["type"] == "LCMS"


def test_float32_precision(ord_dec):
    v = ord_dec.decode(f_float(1, 0.1), "Percentage")["value"]
    assert v == struct.unpack("<f", struct.pack("<f", 0.1))[0]


# ------------------------------------------------------------------------------------------------ design rules
sys.path.insert(0, str(ROOT / "scripts" / "holdout_v2"))
import ord_load as L  # noqa: E402


def test_budget_rule():
    sys.path.insert(0, str(ROOT))
    import run_v2 as RV
    assert [RV.budget_rule(n) for n in (12, 24, 25, 64, 65, 96)] == [8, 8, 10, 10, 20, 20]


def test_largest_factorial_prefers_more_factors_and_drops_sparse_levels():
    import itertools
    lv = {"cu": ["a", "b", "c"], "base": ["x", "y", "z", "s1", "s2"], "solv": ["p", "q"]}
    full = set(itertools.product(["a", "b", "c"], ["x", "y", "z"], ["p", "q"]))
    screen = {("a", s, "p") for s in ("s1", "s2")}                     # screening bases only in one (cu, solv) cell
    tasks = {f"t{i}": full | screen for i in range(10)}
    tasks["t9"] = full - {("a", "x", "p"), ("b", "x", "p"), ("c", "x", "p")}   # 1 of 10 tasks 83% complete
    g = L.largest_factorial(tasks, lv, min_cells=10)
    ch = g["chosen"]
    assert ch["factors"] == ["cu", "base", "solv"] and ch["n_cells"] == 18
    assert ch["levels"]["base"] == ["x", "y", "z"] and abs(ch["share_tasks_complete"] - 0.9) < 1e-12
    assert all(v["n_cells"] < 18 for k, v in g["by_factors"].items() if k == 2) and g["max_cells"]["n_cells"] == 18


def test_largest_factorial_none_when_too_sparse():
    lv = {"f": ["a", "b"], "g": ["x", "y"]}
    tasks = {"t": {("a", "x")}}
    assert L.largest_factorial(tasks, lv, min_cells=4)["chosen"] is None


def test_k_attributes_rules():
    a = L.k_attributes("CC1(OB(OC1(C)C)C2=CC=NC=C2)C")                   # pyridin-4-yl pinacol boronate
    assert a == {"rtype": "boronate (Suzuki)", "carbon": "aromatic", "ring": "N/O/S in ring",
                 "ortho": "no ortho substituent"}
    a = L.k_attributes("Nc1c(Cl)cc(O)cc1")                                # ortho-chloro aniline
    assert a["rtype"].startswith("amine") and a["carbon"] == "aromatic" and a["ortho"] == "ortho substituent"
    a = L.k_attributes("NC(Cc1ccc(N)cc1)=O")                              # amide NH2 is not the coupling N
    assert L.k_coupling_site("NC(Cc1ccc(N)cc1)=O")["kind"] == "amine" and a["carbon"] == "aromatic"
    a = L.k_attributes("CNCC#N")                                          # acyclic secondary amine
    assert a == {"rtype": "amine (Buchwald-Hartwig)", "carbon": "non-aromatic", "ring": "no N/O/S in ring",
                 "ortho": "no ortho substituent"}
    with pytest.raises(ValueError):
        L.k_coupling_site("NCCN")                                         # two candidate amine N


def test_c_attributes_rules():
    a = L.c_attributes("FC1=NC(S(=O)(N)=O)=CC=C1", "OB(O)C1=CC=C(OC)C=C1")
    assert a == {"boronic_acid": "4-OMe", "carbon": "aromatic", "hetaryl": "heteroaromatic ring",
                 "ortho": "no ortho substituent"}
    a = L.c_attributes("O=S(CCC1=CC=CC=C1)(N)=O", "OB(O)C1=CC=C(C(F)(F)F)C=C1")
    assert a["carbon"] == "non-aromatic" and a["hetaryl"] == "no heteroaromatic ring" and a["boronic_acid"] == "4-CF3"
    assert L.c_attributes("IC1=CC=CC=C1S(=O)(N)=O", "x")["ortho"] == "ortho substituent"


def test_k_catalyst_slots_align_shared_and_sort_specific():
    recs = [{"rtype": "BH", "catalyst_name": n} for n in ("X", "rac-B", "Ru", "Br")] + \
           [{"rtype": "SM", "catalyst_name": n} for n in ("X", "dppf", "PEPPSI", "APhos")]
    s = L.k_catalyst_slots(recs)
    assert s[("BH", "X")] == s[("SM", "X")] == "X"
    assert [s[("BH", n)] for n in ("Br", "rac-B", "Ru")] == ["type-specific 1", "type-specific 2", "type-specific 3"]
    assert [s[("SM", n)] for n in ("APhos", "dppf", "PEPPSI")] == ["type-specific 1", "type-specific 2",
                                                                    "type-specific 3"]


def test_redact_removes_outcome_values():
    r = {"outcomes": [{"conversion": {"value": 5.0}, "products": [{"measurements": [
        {"type": "YIELD", "percentage": {"value": 42.0}, "details": "d"}]}]}], "observations": [{"comment": "x"}]}
    s = repr(L.redact(r))
    assert "42" not in s and "5.0" not in s and "'x'" not in s
