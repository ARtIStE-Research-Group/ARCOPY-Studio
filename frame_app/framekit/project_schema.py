"""Check of a project file (format 3) against project_schema.json.

project_schema.json lists every input of ARCOPY once: type, unit, default, limits, allowed values, help text
and Eurocode clause. The web page ARCOPY Studio builds its forms from the same file.

The check is as tolerant as the reader (project_read.py), so that every file the reader accepts passes:
numbers may be written with a comma ("4,5"), yes/no as words, lists as text separated by ";", allowed
values in any case; an empty value counts as missing. Keys starting with "_" are internal (Excel cells)
and are not checked.

check_against_schema(data, where) returns (errors, warnings):
- errors: everything that does not follow the schema, all at once, with the place in the file;
- warnings: names that ARCOPY does not know (for example a misspelled key), which it would ignore.

Checks that need the whole file (names that must exist, positions inside the frame, cover against the
section size) are made by the reader.
"""
import json
import os
import re

SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "project_schema.json")
TRUE = {"y", "yes", "true", "1", "si", "s", "on"}
FALSE = {"n", "no", "false", "0", "off"}
_SCHEMA = None


def load_schema():
    global _SCHEMA
    if _SCHEMA is None:
        with open(SCHEMA_PATH, encoding="utf-8") as fh:
            _SCHEMA = json.load(fh)
    return _SCHEMA


def is_format3(data):
    """True for a file of format 3 (the format checked by the schema): the materials are lists by name."""
    if not isinstance(data, dict):
        return False
    version = data.get("arcopy_project_file", (data.get("project") or {}).get("file_format"))
    m = data.get("materials")
    by_name = isinstance(m, dict) and (isinstance(m.get("concrete"), list) or isinstance(m.get("steel"), list))
    return str(version) == "3" if version is not None else by_name


def _empty(v):
    return v is None or (isinstance(v, str) and v.strip() == "")


def _fmt(v):
    if isinstance(v, float):
        return f"{v:g}"
    return repr(v) if isinstance(v, str) else str(v)


class _Checker:
    def __init__(self, schema, where):
        self.schema = schema
        self.where = where or {}
        self.errors = []
        self.warnings = []
        self.root = {}

    # ------------------------------------------------------------------ helpers
    def resolve(self, s):
        while isinstance(s, dict) and "$ref" in s:
            ref = s["$ref"]
            target = self.schema
            for part in ref.lstrip("#/").split("/"):
                target = target[part]
            extra = {k: v for k, v in s.items() if k != "$ref"}
            s = dict(target, **extra) if extra else target
        return s

    def place(self, path, item_where=None, key=None):
        """Where a value is: the Excel cell when known, otherwise its path in the file."""
        if item_where is not None:
            of = item_where.get("_where_of") or {}
            if key is not None and of.get(key):
                return of[key]
            if item_where.get("_where"):
                return item_where["_where"] + (f", {key}" if key is not None else "")
        dotted = ".".join(str(p) for p in path)
        if dotted in self.where:
            return self.where[dotted]
        return " > ".join(str(p) for p in path) or "the file"

    # ------------------------------------------------------------------ scalar conversions (as the reader)
    @staticmethod
    def as_number(v):
        if isinstance(v, bool):
            return None
        if isinstance(v, (int, float)):
            return float(v)
        try:
            return float(str(v).strip().replace(",", "."))
        except (TypeError, ValueError):
            return None

    @staticmethod
    def as_bool(v):
        if isinstance(v, bool):
            return v
        if isinstance(v, (int, float)) and v in (0, 1):
            return bool(v)
        s = str(v).strip().lower()
        return True if s in TRUE else False if s in FALSE else None

    @staticmethod
    def as_choice(v, choices, aliases=None):
        s = str(v).strip().lower().replace(" ", "")
        for a, c in (aliases or {}).items():
            if s == str(a).lower().replace(" ", ""):
                return c
        for c in choices:
            if c is not None and s == str(c).lower().replace(" ", ""):
                return c
        return None

    # ------------------------------------------------------------------ the check
    def check(self, v, s, path, parent=None, key=None):
        """Errors of value v against schema s (appended to self.errors). Returns the value as converted."""
        s = self.resolve(s)
        where = self.place(path, parent, key)
        n_before = len(self.errors)

        if "anyOf" in s and not any(k in s for k in ("type", "properties")):
            return self.any_of(v, s, path, parent, key, where)

        types = s.get("type")
        types = [types] if isinstance(types, str) else list(types or [])
        if not types:                                     # parts of a rule written without a type
            if any(k in s for k in ("properties", "required", "additionalProperties")) and isinstance(v, dict):
                types = ["object"]
            elif any(k in s for k in ("minimum", "maximum")):
                types = ["number"]
        if _empty(v):
            return None                                   # empty = missing: "required" is checked by the parent
        value = v

        if "const" in s:
            if self.as_choice(v, [s["const"]]) is None:
                self.errors.append(f"{where}: {_fmt(v)} is not valid (it must be {s['const']}).")
            return v

        if "enum" in s:
            c = self.as_choice(v, s["enum"], s.get("x-aliases"))
            if c is None:
                allowed = ", ".join(str(x) for x in s["enum"] if x is not None and x not in s.get("x-legacy", []))   # old values: still read, not proposed
                self.errors.append(f"{where}: '{v}' is not one of: {allowed}.")
                return v
            value = c
        elif "boolean" in types:
            b = self.as_bool(v)
            if b is None:
                self.errors.append(f"{where}: '{v}' is not yes or no.")
                return v
            value = b
        elif "integer" in types or "number" in types:
            if "array" in types and isinstance(v, list):
                pass
            else:
                x = self.as_number(v)
                if x is None:
                    self.errors.append(f"{where}: '{v}' is not a number.")
                    return v
                if "integer" in types and "number" not in types and abs(x - round(x)) > 1e-9:
                    self.errors.append(f"{where}: '{v}' is not a whole number.")
                    return v
                if "minimum" in s and x < s["minimum"]:
                    self.errors.append(f"{where}: {x:.10g} is smaller than the minimum {s['minimum']:.10g}."
                                       + (f" {s['x-why']}" if s.get("x-why") else ""))
                if "maximum" in s and x > s["maximum"]:
                    self.errors.append(f"{where}: {x:.10g} is larger than the maximum {s['maximum']:.10g}.")
                value = int(round(x)) if "integer" in types and "number" not in types else x
        if "array" in types and not isinstance(value, (dict, bool)):
            value = self.array(v, s, path, parent, key, where)
        elif "object" in types:
            if not isinstance(v, dict):
                self.errors.append(f"{where}: a group of values is expected here, not {_fmt(v)}.")
                return v
            value = self.object(v, s, path)
        elif "string" in types and "enum" not in s:
            if isinstance(v, (dict, list)):
                self.errors.append(f"{where}: a text is expected here.")
            elif "minLength" in s and len(str(v).strip()) < s["minLength"]:
                self.errors.append(f"{where}: the text is empty.")
            elif "pattern" in s and not re.search(s["pattern"], str(v)):
                self.errors.append(f"{where}: '{v}' is not valid.")
        elif types and not ({"integer", "number", "boolean", "array", "object", "string"} & set(types)):
            pass

        if isinstance(value, dict) or len(self.errors) == n_before:
            self.conditions(value, s, path)               # groups: always; single values: only when valid
        return value

    def any_of(self, v, s, path, parent, key, where):
        if _empty(v):
            return None
        for option in s["anyOf"]:
            sub = _Checker(self.schema, self.where)
            sub.root = self.root
            sub.check(v, option, path, parent, key)
            if not sub.errors:
                self.warnings += sub.warnings
                return v
        what = (self.resolve(s).get("description") or "").rstrip(".")
        self.errors.append(f"{where}: '{v}' is not valid" + (f" ({what})." if what else "."))
        return v

    def array(self, v, s, path, parent, key, where):
        if isinstance(v, str):
            items = [p.strip() for p in re.split(r"[;\n]", v) if p.strip()]
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            items = [v]
        elif isinstance(v, (list, tuple)):
            items = list(v)
        else:
            self.errors.append(f"{where}: a list is expected here.")
            return v
        if "minItems" in s and len(items) < s["minItems"]:
            self.errors.append(f"{where}: give at least {s['minItems']} value(s).")
        if "maxItems" in s and len(items) > s["maxItems"]:
            self.errors.append(f"{where}: at most {s['maxItems']} values.")
        out = []
        isch = s.get("items")
        for i, item in enumerate(items, 1):
            if isch is None:
                out.append(item)
                continue
            if isinstance(item, dict):
                label = item.get("name") or f"row {i}"
                out.append(self.check(item, isch, list(path) + [label], item, None))
            else:
                out.append(self.check(item, isch, list(path) + [f"value {i}"], parent, key))
        return out

    def object(self, d, s, path):
        props = s.get("properties") or {}
        d = dict(d)
        if "_levels" in d and "levels" in props and not any(k in d for k in ("floors", "storeys", "levels")):
            d["levels"] = d["_levels"]                          # Excel rows: positions in hidden columns
        if "_positions" in d and "positions" in props and not any(k in d for k in ("bays", "lines", "positions")):
            d["positions"] = d["_positions"]
        for name in s.get("required", []):
            if _empty(d.get(name)):
                self.errors.append(f"{self.place(path, d if '_where' in d else None)}: {name} is missing.")
        for name, value in d.items():
            if isinstance(name, str) and name.startswith("_"):
                continue
            if "propertyNames" in s:
                self.property_name(name, s["propertyNames"], path)
            ps = self.resolve(props[name]) if name in props else {}
            if not ps.get("x-checked-always") and not self.applies(ps.get("x-when"), d):
                continue                                  # ARCOPY does not use this value here
            if name in props:
                self.check(value, props[name], list(path) + [name], d if "_where" in d else None, name)
            elif isinstance(s.get("additionalProperties"), dict):
                self.check(value, s["additionalProperties"], list(path) + [name],
                           value if isinstance(value, dict) and "_where" in value else None, None)
            elif s.get("additionalProperties") is False:
                place = self.place(list(path) + [name])
                if s.get("x-unknown-names") == "error":
                    known = ", ".join(props)
                    self.errors.append(f"{place}: '{name}' is not known here (known: {known}).")
                else:
                    near = _closest(name, props)
                    self.warnings.append(f"{place}: '{name}' is not an ARCOPY input and is not used"
                                         + (f" (did you mean {near}?)" if near else "") + ".")
        if "minProperties" in s and len([k for k in d if not str(k).startswith("_")]) < s["minProperties"]:
            self.errors.append(f"{self.place(path)}: give at least {s['minProperties']} value(s).")
        return d

    def applies(self, when, group):
        """x-when: {path or .name: value}; the input is used only when all the values are set."""
        if not when:
            return True
        for key, want in when.items():
            if key.startswith("."):
                have = group.get(key[1:]) if isinstance(group, dict) else None
            else:
                have = self.root
                for part in key.split("."):
                    have = have.get(part) if isinstance(have, dict) else None
            if _empty(have) or (isinstance(have, (list, dict)) and not have):
                return False
            if want == "*":
                continue
            if isinstance(want, bool):
                if self.as_bool(have) is not want:
                    return False
            elif self.as_choice(have, [want], {"EC8": "EN1998-1"}) is None:
                return False
        return True

    def property_name(self, name, rule, path):
        place = self.place(list(path) + [name])
        if "pattern" in rule and not re.search(rule["pattern"], str(name)):
            self.errors.append(f"{place}: the name {name} is not valid ({self.resolve(rule).get('description') or rule['pattern']}).")
        if "not" in rule and "pattern" in rule["not"] and re.search(rule["not"]["pattern"], str(name)):
            self.errors.append(f"{place}: the name {name} is not allowed here.")

    def conditions(self, value, s, path):
        """if / then / else, allOf and the required alternatives (anyOf of required lists) of an object."""
        if isinstance(value, dict):
            alts = [o for o in s.get("anyOf", []) if set(o) == {"required"}]
            if alts and not any(all(not _empty(value.get(k)) for k in o["required"]) for o in alts):
                need = " or ".join(" and ".join(o["required"]) for o in alts)
                self.errors.append(f"{self.place(path, value if '_where' in value else None)}: give {need}.")
        for sub in s.get("allOf", []):
            self.conditions(value, self.resolve(sub), path)
            if "if" not in sub:
                self.check(value, {k: x for k, x in sub.items() if k != "allOf"}, path)
        if "if" in s:
            probe = _Checker(self.schema, self.where)
            probe.root = self.root
            probe.check(value, dict(s["if"], type=s.get("type", "object")), path)
            ok_if = not probe.errors and all(not _empty((value or {}).get(k)) for k in s["if"].get("required", []))
            branch = s.get("then") if ok_if else s.get("else")
            if branch:
                self.check(value, dict(branch, type=s.get("type", "object")), path)


def _closest(name, names):
    import difflib
    m = difflib.get_close_matches(str(name), [str(n) for n in names], n=1, cutoff=0.6)
    return m[0] if m else None


def check_against_schema(data, where=None):
    """(errors, warnings) of a project file of format 3; where = {dotted path: Excel cell} from read_excel."""
    if not is_format3(data):
        return [], []
    c = _Checker(load_schema(), where)
    c.root = data
    c.check(data, c.schema, [])
    return c.errors, c.warnings
