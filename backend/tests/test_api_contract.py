"""The front end's generated client and the schema it is built from."""

import copy
import json
import os

os.environ.setdefault("FIREBASE_SERVICE_ACCOUNT_JSON", "{}")

import pytest  # noqa: E402

import api_contract  # noqa: E402
from api_contract import breaking_changes  # noqa: E402


@pytest.fixture(scope="module")
def spec():
    return api_contract.current_spec()


def test_the_committed_schema_and_client_are_current(capsys):
    assert api_contract.main(["check"]) == 0, capsys.readouterr().err


def test_operation_ids_are_the_handlers_names(spec):
    ids = [op["operationId"] for ops in spec["paths"].values() for op in ops.values()]
    assert len(ids) == len(set(ids))
    assert "run_backtest" in ids and "get_history" in ids
    assert api_contract.NOT_IN_CLIENT <= set(ids)


def test_the_client_has_one_function_per_operation(spec):
    client = api_contract.render_client(spec)
    assert "export const runBacktest = " in client
    assert '"/api/v1/history/{run_id}"' in client
    assert "shareCard" not in client and "stripeWebhook" not in client
    assert "@typedef {Object} BacktestRequest" in client


def test_a_schema_is_compatible_with_itself(spec):
    assert breaking_changes(spec, copy.deepcopy(spec)) == []


# Small hand-written schemas, so each rule is seen on its own.


def _spec(body=None, params=()):
    op = {"operationId": "run", "parameters": list(params)}
    if body is not None:
        op["requestBody"] = {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Req"}}}}
    return {
        "paths": {"/api/v1/run": {"post": op}},
        "components": {"schemas": {"Req": body or {"type": "object", "properties": {}}}},
    }


def _body(**props):
    required = [k for k, v in props.items() if v.pop("required", False)]
    return {"type": "object", "properties": props, "required": required}


def _breaks(old, new):
    return breaking_changes(old, new)


def test_a_removed_operation_breaks():
    old = _spec(_body())
    new = copy.deepcopy(old)
    new["paths"]["/api/v1/other"] = new["paths"].pop("/api/v1/run")
    assert _breaks(old, new) == ["POST /api/v1/run: removed"]


def test_a_new_optional_field_and_a_wider_limit_are_fine():
    old = _spec(_body(n={"type": "integer", "maximum": 10}))
    new = _spec(_body(n={"type": "number", "maximum": 20}, extra={"type": "string", "default": "x"}))
    assert _breaks(old, new) == []


@pytest.mark.parametrize(
    "new_field, expected",
    [
        (None, "POST /api/v1/run body.n: removed"),
        ({"type": "integer", "maximum": 5}, "POST /api/v1/run body.n: maximum lowered to 5"),
        ({"type": "integer", "minimum": 1, "maximum": 10}, "POST /api/v1/run body.n: minimum raised to 1"),
        ({"type": "string", "maximum": 10}, "POST /api/v1/run body.n: no longer accepts integer"),
    ],
)
def test_a_field_removed_or_narrowed_breaks(new_field, expected):
    old = _spec(_body(n={"type": "integer", "maximum": 10}))
    new = _spec(_body(**({"n": new_field} if new_field else {})))
    assert _breaks(old, new) == [expected]


def test_number_to_integer_breaks():
    old = _spec(_body(x={"type": "number"}))
    new = _spec(_body(x={"type": "integer"}))
    assert _breaks(old, new) == ["POST /api/v1/run body.x: no longer accepts number"]


def test_a_newly_required_field_breaks():
    old = _spec(_body(a={"type": "string"}))
    new = _spec(_body(a={"type": "string", "required": True}))
    assert _breaks(old, new) == ["POST /api/v1/run body.a: now required"]


def test_dropping_null_or_an_enum_value_breaks():
    old = _spec(_body(s={"anyOf": [{"type": "number", "maximum": 0.9}, {"type": "null"}]}, k={"enum": ["a", "b"]}))
    new = _spec(_body(s={"type": "number", "maximum": 0.9}, k={"enum": ["a"]}))
    assert _breaks(old, new) == [
        "POST /api/v1/run body.s: no longer accepts null",
        'POST /api/v1/run body.k: no longer accepts "b"',
    ]


def test_limits_inside_a_nullable_field_are_compared():
    old = _spec(_body(s={"anyOf": [{"type": "number", "maximum": 0.9}, {"type": "null"}]}))
    new = _spec(_body(s={"anyOf": [{"type": "number", "maximum": 0.5}, {"type": "null"}]}))
    assert _breaks(old, new) == ["POST /api/v1/run body.s: maximum lowered to 0.5"]


def test_query_parameters():
    limit = {"in": "query", "name": "limit", "schema": {"type": "integer", "maximum": 100}}
    auth = {"in": "header", "name": "authorization", "schema": {"type": "string"}}
    old = _spec(params=[limit, auth])
    assert _breaks(old, _spec(params=[auth])) == ["POST /api/v1/run query parameter limit: removed"]
    page = {"in": "query", "name": "page", "required": True, "schema": {"type": "integer"}}
    assert _breaks(old, _spec(params=[limit, page])) == ["POST /api/v1/run query parameter page: now required"]
    # A header the transport sets is not the client's to break.
    assert _breaks(old, _spec(params=[limit])) == []


def test_the_command_refuses_a_break_unless_it_is_listed(tmp_path, monkeypatch, spec, capsys):
    old = copy.deepcopy(spec)
    old["paths"]["/api/v1/gone"] = {"get": {"operationId": "gone", "parameters": []}}
    path = tmp_path / "old.json"
    path.write_text(json.dumps(old))
    allowed = tmp_path / "ok.txt"
    monkeypatch.setattr(api_contract, "ALLOWED_BREAKS_PATH", allowed)

    assert api_contract.main(["compat", str(path)]) == 1
    assert "BREAKING: GET /api/v1/gone: removed" in capsys.readouterr().err

    allowed.write_text("# meant\nGET /api/v1/gone: removed\n")
    assert api_contract.main(["compat", str(path)]) == 0
    assert "accepted: GET /api/v1/gone: removed" in capsys.readouterr().err
