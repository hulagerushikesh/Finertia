"""The API contract between this server and the front end.

The OpenAPI schema FastAPI builds from the routes is the contract. This module
does three things with it:

- ``write``: saves the schema to ``frontend/openapi.json`` and generates the
  front end's client, ``frontend/src/api.gen.js``, from it: one function per
  operation, with its method, path, parameters and body, and a JSDoc type for
  every request body.
- ``check``: fails when either file is not what the routes produce now, so a
  route changed without regenerating the client fails CI.
- ``compat OLD.json``: lists the changes from an older schema (main's, in CI)
  that would break a front end built against it: an operation or parameter
  removed, a request field removed, newly required or narrowed. The site and
  the API deploy separately, and a browser can hold the old page for hours,
  so the API has to keep accepting what the previous front end sends.

A break that is meant (the front end already sends something else) is
accepted by adding the exact line the check prints to
``api_breaking_ok.txt``, in the same pull request; empty that file once the
change is on main.

Responses are not typed: the routes return plain dicts, so the schema says
nothing about them and neither does this check.

    cd backend && python -m api_contract write
    cd backend && python -m api_contract check
    cd backend && python -m api_contract compat /tmp/main-openapi.json
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT / "frontend" / "openapi.json"
CLIENT_PATH = ROOT / "frontend" / "src" / "api.gen.js"
ALLOWED_BREAKS_PATH = Path(__file__).resolve().parent / "api_breaking_ok.txt"

# In the schema, not in the client: the card and share page are images and
# HTML for link previews, billing is switched off (non-commercial mode), and
# the alert "stop" pages are opened from an email, not by the site.
NOT_IN_CLIENT = {"share_page", "share_card", "stripe_webhook", "create_checkout", "alert_off_page", "alert_off"}


# ---------------------------------------------------------------- the schema


def current_spec() -> dict:
    os.environ.setdefault("FIREBASE_SERVICE_ACCOUNT_JSON", "{}")
    import main

    return main.app.openapi()


def render_spec(spec: dict) -> str:
    return json.dumps(spec, indent=2, ensure_ascii=False) + "\n"


# ---------------------------------------------------------------- the client


def _camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(p[:1].upper() + p[1:] for p in rest)


def _jsdoc_type(schema: dict) -> str:
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]
    if "anyOf" in schema or "oneOf" in schema:
        parts = [_jsdoc_type(s) for s in schema.get("anyOf") or schema.get("oneOf")]
        return "(" + "|".join(dict.fromkeys(parts)) + ")"
    if "enum" in schema:
        return "(" + "|".join(json.dumps(v) for v in schema["enum"]) + ")"
    kind = schema.get("type")
    if kind == "array":
        return f"Array<{_jsdoc_type(schema.get('items', {}))}>"
    if kind == "object":
        return "Object<string, *>"
    return {"string": "string", "integer": "number", "number": "number", "boolean": "boolean", "null": "null"}.get(
        kind, "*"
    )


def _comment(text: str) -> str:
    return text.replace("*/", "*\\/")


def _typedefs(spec: dict) -> list[str]:
    out = []
    for name, schema in spec.get("components", {}).get("schemas", {}).items():
        if name in ("HTTPValidationError", "ValidationError"):
            continue
        required = set(schema.get("required", []))
        lines = ["/**", f" * @typedef {{Object}} {name}"]
        for prop, sub in schema.get("properties", {}).items():
            label = prop if prop in required else f"[{prop}]"
            note = f" Default {json.dumps(sub['default'])}." if "default" in sub else ""
            lines.append(f" * @property {{{_jsdoc_type(sub)}}} {label}{_comment(note)}")
        lines.append(" */")
        out.append("\n".join(lines))
    return out


def _operations(spec: dict):
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            if op["operationId"] in NOT_IN_CLIENT:
                continue
            yield path, method.upper(), op


def render_client(spec: dict) -> str:
    out = [
        "// GENERATED from frontend/openapi.json by backend/api_contract.py. Do not edit:",
        "// change the route, then run `cd backend && python -m api_contract write`.",
        "// CI fails when this file or the schema is out of date.",
        "/* eslint-disable */",
        "",
        *[t + "\n" for t in _typedefs(spec)],
        "/**",
        " * Builds the URL and hands it to `send(method, url, body)`.",
        " * An argument the operation does not take, or a required one left out,",
        " * rejects here rather than reaching the server as a confusing 422.",
        " */",
        "async function call(send, method, template, args, op) {",
        "  const known = new Set([...op.path, ...op.query, ...(op.body ? [\"body\"] : [])]);",
        "  for (const key of Object.keys(args)) {",
        "    if (!known.has(key)) throw new Error(`${op.id}: unknown argument \"${key}\"`);",
        "  }",
        "  for (const key of op.required) {",
        "    if (args[key] === undefined) throw new Error(`${op.id}: \"${key}\" is required`);",
        "  }",
        "  const path = template.replace(/\\{(\\w+)\\}/g, (_, key) => encodeURIComponent(String(args[key])));",
        "  const query = new URLSearchParams();",
        "  for (const key of op.query) {",
        "    const value = args[key];",
        "    if (value !== undefined && value !== null && value !== \"\") query.append(key, String(value));",
        "  }",
        "  const qs = query.toString();",
        "  return send(method, qs ? `${path}?${qs}` : path, op.body ? args.body : undefined);",
        "}",
        "",
    ]
    for path, method, op in _operations(spec):
        params = [p for p in op.get("parameters", []) if p["in"] in ("path", "query")]
        body = op.get("requestBody")
        required = [p["name"] for p in params if p.get("required")]
        if body and body.get("required"):
            required.append("body")
        arg_types = [
            f"{p['name']}{'' if p.get('required') else '?'}: {_jsdoc_type(p.get('schema', {}))}" for p in params
        ]
        if body:
            schema = body["content"]["application/json"]["schema"]
            arg_types.append(f"body{'' if body.get('required') else '?'}: {_jsdoc_type(schema)}")
        summary = (op.get("description") or op.get("summary") or "").strip().splitlines()[0]
        meta = {
            "id": op["operationId"],
            "path": [p["name"] for p in params if p["in"] == "path"],
            "query": [p["name"] for p in params if p["in"] == "query"],
            "required": required,
            "body": bool(body),
        }
        default = "" if required else " = {}"
        out += [
            "/**",
            f" * {method} {path}: {_comment(summary)}",
            " * @param {(method: string, url: string, body?: *) => Promise<*>} send",
            f" * @param {{{{{', '.join(arg_types)}}}}} args" if arg_types else " * @param {{}} [args]",
            " */",
            f"export const {_camel(op['operationId'])} = (send, args{default}) =>",
            f"  call(send, {json.dumps(method)}, {json.dumps(path)}, args, {json.dumps(meta)});",
            "",
        ]
    return "\n".join(out)


# ---------------------------------------------------------------- compatibility


def _resolve(schema: dict, spec: dict) -> dict:
    while "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        schema = spec["components"]["schemas"][name]
    return schema


def _core(schema: dict, spec: dict) -> tuple[dict, set[str]]:
    """(the schema without its null option, the JSON types it accepts)."""
    schema = _resolve(schema, spec)
    members = schema.get("anyOf") or schema.get("oneOf")
    if members:
        resolved = [_resolve(m, spec) for m in members]
        types = set()
        for m in resolved:
            types |= _core(m, spec)[1]
        rest = [m for m in resolved if m.get("type") != "null"]
        return (rest[0] if len(rest) == 1 else {}), types
    kind = schema.get("type")
    if kind is None:
        return schema, {"any"}
    return schema, ({kind} if isinstance(kind, str) else set(kind))


_LOWER = ("minimum", "exclusiveMinimum", "minLength", "minItems")
_UPPER = ("maximum", "exclusiveMaximum", "maxLength", "maxItems")


def _schema_breaks(where: str, old: dict, new: dict, old_spec: dict, new_spec: dict, depth: int = 0) -> list[str]:
    if depth > 8:
        return []
    old_s, old_t = _core(old, old_spec)
    new_s, new_t = _core(new, new_spec)
    out = []
    if "any" not in new_t:
        # A number field takes every integer; an integer field refuses 1.5.
        lost = {t for t in old_t if t not in new_t and not (t == "integer" and "number" in new_t)}
        if "any" in old_t or lost:
            gone = "anything" if "any" in old_t else ", ".join(sorted(lost))
            out.append(f"{where}: no longer accepts {gone}")
    for key in _LOWER:
        if key in new_s and (key not in old_s or new_s[key] > old_s[key]):
            out.append(f"{where}: {key} raised to {new_s[key]}")
    for key in _UPPER:
        if key in new_s and (key not in old_s or new_s[key] < old_s[key]):
            out.append(f"{where}: {key} lowered to {new_s[key]}")
    if "enum" in old_s or "enum" in new_s:
        if "enum" in new_s:
            dropped = [v for v in old_s.get("enum", []) if v not in new_s["enum"]]
            if "enum" not in old_s or dropped:
                out.append(f"{where}: no longer accepts {', '.join(json.dumps(v) for v in dropped) or 'any value'}")
    old_props, new_props = old_s.get("properties", {}), new_s.get("properties", {})
    for prop, sub in old_props.items():
        if prop not in new_props:
            out.append(f"{where}.{prop}: removed")
        else:
            out += _schema_breaks(f"{where}.{prop}", sub, new_props[prop], old_spec, new_spec, depth + 1)
    old_req = set(old_s.get("required", []))
    for prop in new_s.get("required", []):
        if prop not in old_req:
            out.append(f"{where}.{prop}: now required")
    if "items" in old_s and "items" in new_s:
        out += _schema_breaks(f"{where}[]", old_s["items"], new_s["items"], old_spec, new_spec, depth + 1)
    return out


def breaking_changes(old: dict, new: dict) -> list[str]:
    """What a client built against `old` would send that `new` refuses."""
    out = []
    for path, ops in old["paths"].items():
        for method, op in ops.items():
            where = f"{method.upper()} {path}"
            new_op = new["paths"].get(path, {}).get(method)
            if new_op is None:
                out.append(f"{where}: removed")
                continue
            old_params = {(p["in"], p["name"]): p for p in op.get("parameters", []) if p["in"] != "header"}
            new_params = {(p["in"], p["name"]): p for p in new_op.get("parameters", []) if p["in"] != "header"}
            for key, p in old_params.items():
                label = f"{where} {key[0]} parameter {key[1]}"
                if key not in new_params:
                    out.append(f"{label}: removed")
                else:
                    out += _schema_breaks(label, p.get("schema", {}), new_params[key].get("schema", {}), old, new)
            for key, p in new_params.items():
                if p.get("required") and not old_params.get(key, {}).get("required"):
                    out.append(f"{where} {key[0]} parameter {key[1]}: now required")
            old_body, new_body = op.get("requestBody"), new_op.get("requestBody")
            if old_body and not new_body:
                out.append(f"{where} body: removed")
            elif new_body:
                if new_body.get("required") and not (old_body or {}).get("required"):
                    out.append(f"{where} body: now required")
                if old_body:
                    out += _schema_breaks(
                        f"{where} body",
                        old_body["content"]["application/json"]["schema"],
                        new_body["content"]["application/json"]["schema"],
                        old,
                        new,
                    )
    return out


def allowed_breaks() -> set[str]:
    if not ALLOWED_BREAKS_PATH.exists():
        return set()
    lines = ALLOWED_BREAKS_PATH.read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")}


# ---------------------------------------------------------------- command line


def main(argv: list[str]) -> int:
    command = argv[0] if argv else ""
    spec = current_spec()
    if command == "write":
        SPEC_PATH.write_text(render_spec(spec), encoding="utf-8")
        CLIENT_PATH.write_text(render_client(spec), encoding="utf-8")
        print(f"wrote {SPEC_PATH.relative_to(ROOT)} and {CLIENT_PATH.relative_to(ROOT)}")
        return 0
    if command == "check":
        stale = [
            p.relative_to(ROOT)
            for p, text in ((SPEC_PATH, render_spec(spec)), (CLIENT_PATH, render_client(spec)))
            if not p.exists() or p.read_text(encoding="utf-8") != text
        ]
        for p in stale:
            print(f"{p} is out of date: run `cd backend && python -m api_contract write`", file=sys.stderr)
        return 1 if stale else 0
    if command == "compat" and len(argv) == 2:
        old = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
        ok = allowed_breaks()
        breaks = breaking_changes(old, spec)
        refused = [b for b in breaks if b not in ok]
        for b in breaks:
            print(("accepted: " if b in ok else "BREAKING: ") + b, file=sys.stderr)
        if refused:
            print(
                "\nA front end built on main would send requests this API refuses. Keep the old "
                "field or path working, or, if the break is meant, add the lines above to "
                "backend/api_breaking_ok.txt.",
                file=sys.stderr,
            )
        return 1 if refused else 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
