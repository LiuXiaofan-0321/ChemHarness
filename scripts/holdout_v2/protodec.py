"""Pure-Python protobuf (proto3) decoder driven by a .proto schema text.

Written because `protobuf` / `ord-schema` are not installed (and installing packages is not permitted). It reads the
official ORD schema (`reaction.proto`, copied next to this file with its licence header) and decodes serialized
`ord.Reaction` messages into plain Python dicts.

Schema parser: comments (// and /* */), `syntax`, `package`, `import` / `option` (ignored), messages and nested
messages, enums (nested or top level), fields with `repeated` / `optional` labels, `map<K, V>` fields, `oneof` blocks,
`reserved` statements and field options in [...] (ignored). Type references are resolved by protobuf scoping rules
(innermost enclosing scope first, then outwards to the package and the root).

Wire decoder: varint (int32 / int64 / uint32 / uint64 / bool / enum, sint32 / sint64 by zigzag), 64-bit (double,
fixed64, sfixed64), length-delimited (string, bytes, sub-messages, packed repeated scalars, map entries), 32-bit
(float, fixed32, sfixed32). Repeated scalars are accepted packed or unpacked. Maps are decoded from their repeated
key (1) / value (2) entry messages into dicts. Setting a oneof member clears the other members. A repeated occurrence
of a singular sub-message is merged (protobuf semantics). Unknown fields are skipped and counted under '_unknown'.
Enum values are returned as their names (an unknown number is returned as the int). Absent fields are absent from the
dict (proto3 has no presence for most scalars; callers use .get with a default).
"""
from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field

VARINT_TYPES = {"int32", "int64", "uint32", "uint64", "sint32", "sint64", "bool"}
FIXED64_TYPES = {"double", "fixed64", "sfixed64"}
FIXED32_TYPES = {"float", "fixed32", "sfixed32"}
LEN_SCALARS = {"string", "bytes"}
SCALARS = VARINT_TYPES | FIXED64_TYPES | FIXED32_TYPES | LEN_SCALARS
WT_VARINT, WT_I64, WT_LEN, WT_SGROUP, WT_EGROUP, WT_I32 = 0, 1, 2, 3, 4, 5


class DecodeError(ValueError):
    pass


# ================================================================================================ schema
@dataclass
class FieldDesc:
    name: str
    number: int
    type: str                      # scalar name, or (after resolution) the full name of a message / enum
    label: str = "singular"        # singular | optional | repeated
    kind: str = "scalar"           # scalar | message | enum  (filled at resolution)
    oneof: str | None = None
    map_key: str | None = None     # for map fields: key scalar type
    map_value: str | None = None   # for map fields: value type (resolved full name or scalar)
    map_value_kind: str | None = None

    @property
    def is_map(self) -> bool:
        return self.map_key is not None


@dataclass
class MessageDesc:
    full_name: str
    fields: dict = field(default_factory=dict)       # number -> FieldDesc
    oneofs: dict = field(default_factory=dict)       # oneof name -> [field names]


@dataclass
class EnumDesc:
    full_name: str
    values: dict = field(default_factory=dict)       # number -> name (first name wins for aliases)


_TOKEN = re.compile(r'\s*(?:("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')|([A-Za-z_][A-Za-z0-9_.]*)|(-?\d+(?:\.\d+)?)|(.))',
                    re.S)


def _strip_comments(text: str) -> str:
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c in "\"'":                                   # string literal: copy verbatim
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                raise ValueError("unterminated block comment")
            out.append(" ")
            i = j + 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def tokenize(text: str) -> list:
    text = _strip_comments(text)
    toks, pos = [], 0
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if m is None or m.end() == pos:
            break
        pos = m.end()
        tok = next((g for g in m.groups() if g is not None), None)
        if tok is not None and tok.strip():
            toks.append(tok)
    return toks


class Schema:
    """Messages and enums of one .proto text, by full name ('pkg.Outer.Inner')."""

    def __init__(self, text: str):
        self.package = ""
        self.messages: dict = {}
        self.enums: dict = {}
        self._toks = tokenize(text)
        self._i = 0
        self._pending: list = []                     # (scope, FieldDesc) to resolve
        self._parse_file()
        self._resolve()

    # -------------------------------------------------------------------------------------------- tokens
    def _peek(self, k: int = 0):
        j = self._i + k
        return self._toks[j] if j < len(self._toks) else None

    def _next(self):
        if self._i >= len(self._toks):
            raise ValueError("unexpected end of schema")
        t = self._toks[self._i]
        self._i += 1
        return t

    def _expect(self, t):
        got = self._next()
        if got != t:
            raise ValueError(f"schema parse error: expected {t!r}, got {got!r} (token {self._i})")

    def _skip_statement(self):
        depth = 0
        while True:
            t = self._next()
            if t == "{":
                depth += 1
            elif t == "}":
                depth -= 1
                if depth == 0:
                    return
            elif t == ";" and depth == 0:
                return

    # -------------------------------------------------------------------------------------------- grammar
    def _parse_file(self):
        while self._peek() is not None:
            t = self._peek()
            if t == "syntax":
                self._skip_statement()
            elif t == "package":
                self._next()
                self.package = self._next()
                self._expect(";")
            elif t in ("import", "option"):
                self._skip_statement()
            elif t == "message":
                self._parse_message(self.package)
            elif t == "enum":
                self._parse_enum(self.package)
            elif t == ";":
                self._next()
            elif t in ("service", "extend"):
                self._skip_statement()
            else:
                raise ValueError(f"schema parse error at top level: {t!r}")

    @staticmethod
    def _join(scope: str, name: str) -> str:
        return f"{scope}.{name}" if scope else name

    def _parse_enum(self, scope: str):
        self._expect("enum")
        name = self._join(scope, self._next())
        ed = EnumDesc(name)
        self._expect("{")
        while self._peek() != "}":
            t = self._peek()
            if t in ("option", "reserved"):
                self._skip_statement()
                continue
            if t == ";":
                self._next()
                continue
            vname = self._next()
            self._expect("=")
            num = int(self._next())
            if self._peek() == "[":
                while self._next() != "]":
                    pass
            self._expect(";")
            ed.values.setdefault(num, vname)
        self._expect("}")
        self.enums[name] = ed

    def _parse_field(self, scope: str, md: MessageDesc, oneof: str | None = None):
        label = "singular"
        if self._peek() in ("repeated", "optional", "required"):
            label = self._next()
            label = "optional" if label == "required" else label
        if self._peek() == "map":
            self._next()
            self._expect("<")
            kt = self._next()
            self._expect(",")
            vt = self._next()
            self._expect(">")
            fname = self._next()
            self._expect("=")
            num = int(self._next())
            fd = FieldDesc(fname, num, "map", label="repeated", map_key=kt, map_value=vt)
        else:
            ft = self._next()
            fname = self._next()
            self._expect("=")
            num = int(self._next())
            fd = FieldDesc(fname, num, ft, label=label, oneof=oneof)
        if self._peek() == "[":
            while self._next() != "]":
                pass
        self._expect(";")
        if num in md.fields:
            raise ValueError(f"duplicate field number {num} in {md.full_name}")
        md.fields[num] = fd
        if oneof is not None:
            md.oneofs.setdefault(oneof, []).append(fname)
        self._pending.append((md.full_name, fd))

    def _parse_message(self, scope: str):
        self._expect("message")
        name = self._join(scope, self._next())
        md = MessageDesc(name)
        self.messages[name] = md
        self._expect("{")
        while self._peek() != "}":
            t = self._peek()
            if t == "message":
                self._parse_message(name)
            elif t == "enum":
                self._parse_enum(name)
            elif t == "oneof":
                self._next()
                oname = self._next()
                self._expect("{")
                while self._peek() != "}":
                    if self._peek() == "option":
                        self._skip_statement()
                        continue
                    self._parse_field(name, md, oneof=oname)
                self._expect("}")
            elif t in ("option", "reserved", "extensions", "extend"):
                self._skip_statement()
            elif t == ";":
                self._next()
            else:
                self._parse_field(name, md)
        self._expect("}")

    # -------------------------------------------------------------------------------------------- resolution
    def resolve_type(self, scope: str, ref: str) -> tuple:
        """(kind, full name) of type reference `ref` used inside message `scope`."""
        if ref in SCALARS:
            return "scalar", ref
        if ref.startswith("."):
            full = ref[1:]
            return self._kind_of(full), full
        parts = scope.split(".") if scope else []
        for k in range(len(parts), -1, -1):
            cand = ".".join(parts[:k] + [ref]) if k else ref
            kind = self._kind_of(cand)
            if kind is not None:
                return kind, cand
        raise ValueError(f"unresolved type {ref!r} in {scope}")

    def _kind_of(self, full: str):
        if full in self.messages:
            return "message"
        if full in self.enums:
            return "enum"
        return None

    def _resolve(self):
        for scope, fd in self._pending:
            if fd.is_map:
                if fd.map_key not in SCALARS or fd.map_key in ("float", "double", "bytes"):
                    raise ValueError(f"invalid map key type {fd.map_key}")
                fd.map_value_kind, fd.map_value = self.resolve_type(scope, fd.map_value)
                fd.kind = "map"
            else:
                fd.kind, fd.type = self.resolve_type(scope, fd.type)
        self._pending = []

    def message(self, name: str) -> MessageDesc:
        if name in self.messages:
            return self.messages[name]
        full = self._join(self.package, name)
        return self.messages[full]

    def full_name(self, name: str) -> str:
        return name if name in self.messages else self._join(self.package, name)


# ================================================================================================ wire format
def read_varint(buf, pos: int) -> tuple:
    result, shift = 0, 0
    n = len(buf)
    while True:
        if pos >= n:
            raise DecodeError("truncated varint")
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, pos
        shift += 7
        if shift >= 70:
            raise DecodeError("varint too long")


def _signed64(v: int) -> int:
    v &= (1 << 64) - 1
    return v - (1 << 64) if v >= 1 << 63 else v


def _signed32(v: int) -> int:
    v &= (1 << 32) - 1
    return v - (1 << 32) if v >= 1 << 31 else v


def _zigzag(v: int) -> int:
    return (v >> 1) ^ -(v & 1)


def _varint_value(t: str, v: int):
    if t == "int32":
        return _signed32(v)
    if t == "int64":
        return _signed64(v)
    if t == "uint32":
        return v & 0xFFFFFFFF
    if t == "uint64":
        return v & 0xFFFFFFFFFFFFFFFF
    if t == "sint32":
        return _signed32(_zigzag(v & 0xFFFFFFFF))
    if t == "sint64":
        return _zigzag(v & 0xFFFFFFFFFFFFFFFF)
    if t == "bool":
        return v != 0
    raise DecodeError(f"not a varint type: {t}")


_FIX = {"double": "<d", "fixed64": "<Q", "sfixed64": "<q", "float": "<f", "fixed32": "<I", "sfixed32": "<i"}


def _wire_type_of(kind: str, t: str) -> int:
    if kind == "enum" or t in VARINT_TYPES:
        return WT_VARINT
    if t in FIXED64_TYPES:
        return WT_I64
    if t in FIXED32_TYPES:
        return WT_I32
    return WT_LEN


def _skip(buf, pos: int, wt: int, end: int) -> int:
    if wt == WT_VARINT:
        _, pos = read_varint(buf, pos)
    elif wt == WT_I64:
        pos += 8
    elif wt == WT_I32:
        pos += 4
    elif wt == WT_LEN:
        ln, pos = read_varint(buf, pos)
        pos += ln
    elif wt == WT_SGROUP:
        raise DecodeError("groups are not supported")
    else:
        raise DecodeError(f"invalid wire type {wt}")
    if pos > end:
        raise DecodeError("truncated field")
    return pos


class Decoder:
    def __init__(self, schema: Schema):
        self.schema = schema

    def _scalar(self, kind: str, t: str, buf, pos: int, wt: int, end: int):
        """One value of a scalar / enum field whose wire type is the type's own (not packed)."""
        if kind == "enum":
            v, pos = read_varint(buf, pos)
            num = _signed32(v)
            return self.schema.enums[t].values.get(num, num), pos
        if t in VARINT_TYPES:
            v, pos = read_varint(buf, pos)
            return _varint_value(t, v), pos
        if t in _FIX:
            size = 8 if t in FIXED64_TYPES else 4
            if pos + size > end:
                raise DecodeError("truncated fixed-width value")
            return struct.unpack_from(_FIX[t], buf, pos)[0], pos + size
        ln, pos = read_varint(buf, pos)
        if pos + ln > end:
            raise DecodeError("truncated length-delimited value")
        raw = bytes(buf[pos:pos + ln])
        if t == "string":
            return raw.decode("utf-8"), pos + ln
        return raw, pos + ln

    def _value(self, kind: str, t: str, buf, pos: int, wt: int, end: int):
        if kind == "message":
            if wt != WT_LEN:
                raise DecodeError(f"wire type {wt} for message {t}")
            ln, pos = read_varint(buf, pos)
            if pos + ln > end:
                raise DecodeError("truncated sub-message")
            return self.decode_message(buf, t, pos, pos + ln), pos + ln
        exp = _wire_type_of(kind, t)
        if wt != exp:
            raise DecodeError(f"wire type {wt} for {kind} {t} (expected {exp})")
        return self._scalar(kind, t, buf, pos, wt, end)

    def decode_message(self, buf, msg: str, pos: int = 0, end: int | None = None) -> dict:
        md = self.schema.messages[msg]
        end = len(buf) if end is None else end
        out: dict = {}
        while pos < end:
            tag, pos = read_varint(buf, pos)
            num, wt = tag >> 3, tag & 7
            if num == 0:
                raise DecodeError("field number 0")
            fd = md.fields.get(num)
            if fd is None:
                pos = _skip(buf, pos, wt, end)
                out.setdefault("_unknown", []).append(num)
                continue
            if fd.is_map:
                if wt != WT_LEN:
                    raise DecodeError("map entry must be length-delimited")
                ln, pos = read_varint(buf, pos)
                if pos + ln > end:
                    raise DecodeError("truncated map entry")
                k, v = self._map_entry(fd, buf, pos, pos + ln)
                out.setdefault(fd.name, {})[k] = v
                pos += ln
                continue
            if fd.label == "repeated":
                lst = out.setdefault(fd.name, [])
                if fd.kind != "message" and wt == WT_LEN and fd.type not in LEN_SCALARS:   # packed
                    ln, pos = read_varint(buf, pos)
                    stop = pos + ln
                    if stop > end:
                        raise DecodeError("truncated packed field")
                    ewt = _wire_type_of(fd.kind, fd.type)
                    while pos < stop:
                        v, pos = self._scalar(fd.kind, fd.type, buf, pos, ewt, stop)
                        lst.append(v)
                    if pos != stop:
                        raise DecodeError("packed field overrun")
                else:
                    v, pos = self._value(fd.kind, fd.type, buf, pos, wt, end)
                    lst.append(v)
                continue
            v, pos = self._value(fd.kind, fd.type, buf, pos, wt, end)
            if fd.oneof is not None:
                for other in md.oneofs[fd.oneof]:
                    if other != fd.name:
                        out.pop(other, None)
            if fd.kind == "message" and isinstance(out.get(fd.name), dict):
                out[fd.name] = _merge(out[fd.name], v)
            else:
                out[fd.name] = v
        if pos != end:
            raise DecodeError("message overrun")
        return out

    def _map_entry(self, fd: FieldDesc, buf, pos: int, end: int):
        key, val = None, None
        while pos < end:
            tag, pos = read_varint(buf, pos)
            num, wt = tag >> 3, tag & 7
            if num == 1:
                key, pos = self._value("scalar", fd.map_key, buf, pos, wt, end)
            elif num == 2:
                v, pos = self._value(fd.map_value_kind, fd.map_value, buf, pos, wt, end)
                val = _merge(val, v) if (fd.map_value_kind == "message" and isinstance(val, dict)) else v
            else:
                pos = _skip(buf, pos, wt, end)
        if key is None:
            key = "" if fd.map_key == "string" else (False if fd.map_key == "bool" else 0)
        if val is None:
            val = {} if fd.map_value_kind == "message" else (
                "" if fd.map_value == "string" else b"" if fd.map_value == "bytes" else
                self.schema.enums[fd.map_value].values.get(0, 0) if fd.map_value_kind == "enum" else
                False if fd.map_value == "bool" else 0)
        return key, val

    def decode(self, data: bytes, msg: str) -> dict:
        return self.decode_message(memoryview(data), self.schema.full_name(msg))


def _merge(a: dict, b: dict) -> dict:
    """Protobuf merge of b into a (singular scalars / messages overwritten / merged, repeated concatenated)."""
    out = dict(a)
    for k, v in b.items():
        if k in out and isinstance(out[k], list) and isinstance(v, list):
            out[k] = out[k] + v
        elif k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_schema(path) -> Schema:
    with open(path, encoding="utf-8") as fh:
        return Schema(fh.read())
