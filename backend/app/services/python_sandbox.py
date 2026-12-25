"""Isolated Python analysis sandbox with AST allowlist and process limits."""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
from typing import Any

TIMEOUT_SECONDS = 5
MEMORY_BYTES = 128 * 1024 * 1024

BLOCKED_NAMES = {
    "os", "sys", "subprocess", "socket", "open", "eval", "exec", "__import__",
    "compile", "input", "breakpoint", "globals", "locals", "vars", "getattr",
    "setattr", "delattr", "memoryview", "exit", "quit", "help", "credits",
}
ALLOWED_MODULES = {"math", "statistics", "json", "datetime", "decimal", "collections", "itertools", "functools", "re"}
ALLOWED_NODES = (
    ast.Module, ast.Expr, ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Return,
    ast.If, ast.For, ast.While, ast.Break, ast.Continue, ast.Pass,
    ast.FunctionDef, ast.arguments, ast.arg, ast.Call, ast.keyword,
    ast.Name, ast.Load, ast.Store, ast.Constant, ast.List, ast.Tuple, ast.Dict,
    ast.Set, ast.Subscript, ast.Slice, ast.Attribute, ast.BinOp, ast.UnaryOp,
    ast.BoolOp, ast.Compare, ast.IfExp, ast.ListComp, ast.DictComp, ast.SetComp,
    ast.GeneratorExp, ast.comprehension, ast.JoinedStr, ast.FormattedValue,
    ast.Lambda, ast.Starred, ast.Assert, ast.Import, ast.ImportFrom, ast.alias,
    ast.operator, ast.unaryop, ast.boolop, ast.cmpop, ast.expr_context,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow,
    ast.LShift, ast.RShift, ast.BitOr, ast.BitXor, ast.BitAnd, ast.MatMult,
    ast.UAdd, ast.USub, ast.Not, ast.Invert, ast.And, ast.Or,
    ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Is, ast.IsNot,
    ast.In, ast.NotIn, ast.Index if hasattr(ast, "Index") else ast.Slice,
)


class SandboxError(ValueError):
    pass


def _validate(tree: ast.AST) -> None:
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED_NODES) and not isinstance(node, ast.operator) and type(node).__name__ not in {
            "ExtSlice", "Param",
        }:
            # Allow operator/context helper nodes that appear as types above.
            if isinstance(node, (ast.operator, ast.unaryop, ast.boolop, ast.cmpop, ast.expr_context)):
                continue
            raise SandboxError(f"Disallowed syntax: {type(node).__name__}")
        if isinstance(node, ast.Name) and (node.id in BLOCKED_NAMES or node.id.startswith("__")):
            raise SandboxError(f"Disallowed name: {node.id}")
        if isinstance(node, ast.Attribute) and (node.attr.startswith("__") or node.attr in BLOCKED_NAMES):
            raise SandboxError(f"Disallowed attribute: {node.attr}")
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_MODULES:
                    raise SandboxError(f"Disallowed import: {alias.name}")
        if isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if mod not in ALLOWED_MODULES:
                raise SandboxError(f"Disallowed import: {node.module}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in BLOCKED_NAMES:
            raise SandboxError(f"Disallowed call: {node.func.id}")


RUNNER = r'''
import json, math, statistics, datetime, decimal, collections, itertools, functools, re, sys
SAFE = {
    "math": math, "statistics": statistics, "datetime": datetime, "decimal": decimal,
    "collections": collections, "itertools": itertools, "functools": functools, "re": re, "json": json,
    "abs": abs, "min": min, "max": max, "sum": sum, "len": len, "range": range, "enumerate": enumerate,
    "zip": zip, "sorted": sorted, "round": round, "float": float, "int": int, "str": str, "bool": bool,
    "list": list, "dict": dict, "tuple": tuple, "set": set, "any": any, "all": all, "map": map, "filter": filter,
    "True": True, "False": False, "None": None,
}
payload = json.loads(sys.stdin.read())
SAFE["records"] = payload.get("records") or []
SAFE["inputs"] = payload.get("inputs") or {}
ns = dict(SAFE)
exec(compile(payload["code"], "<sandbox>", "exec"), {"__builtins__": {}}, ns)
result = ns.get("result", ns.get("output"))
print(json.dumps({"ok": True, "result": result}, default=str))
'''


def validate_code(code: str) -> ast.AST:
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise SandboxError(f"Invalid Python: {exc}") from exc
    _validate(tree)
    return tree


def run_analysis(code: str, records: list[dict] | None = None, inputs: dict | None = None, timeout: float = TIMEOUT_SECONDS) -> dict[str, Any]:
    validate_code(code)
    timeout = min(float(timeout or TIMEOUT_SECONDS), TIMEOUT_SECONDS)
    payload = json.dumps({"code": code, "records": records or [], "inputs": inputs or {}})
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONSAFEPATH": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    with tempfile.TemporaryDirectory(prefix="dealflow-sandbox-") as tmp:
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", _preexec_wrapper()],
                input=payload,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=tmp,
                env=env,
            )
        except subprocess.TimeoutExpired as exc:
            raise SandboxError("Sandbox timed out.") from exc
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "sandbox failed").strip()[:500]
        raise SandboxError(err)
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception as exc:
        raise SandboxError("Sandbox returned an unreadable result.") from exc


def _preexec_wrapper() -> str:
    # Apply resource limits inside the isolated interpreter, then run the user code.
    return f"""
import resource, sys
resource.setrlimit(resource.RLIMIT_AS, ({MEMORY_BYTES}, {MEMORY_BYTES}))
resource.setrlimit(resource.RLIMIT_CPU, ({TIMEOUT_SECONDS}, {TIMEOUT_SECONDS}))
resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (16, 16))
{RUNNER}
"""
