"""Catch local guard accumulators updated on only one split, without running the judge."""

import ast
from collections.abc import Iterator

_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def _local(node: ast.AST, bound: frozenset[str] = frozenset()) -> Iterator[ast.AST]:
    if isinstance(node, ast.Name) and node.id in bound:
        return
    yield node
    if isinstance(node, _COMPREHENSIONS):
        # Each iterable sees the preceding bindings. A target shadows the
        # enclosing name in the filters, subsequent clauses and result.
        for clause in node.generators:
            yield clause
            yield from _local(clause.iter, bound)
            bound = bound.union(
                n.id for n in ast.walk(clause.target) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
            )
            yield from _local(clause.target, bound)
            for condition in clause.ifs:
                yield from _local(condition, bound)
        for value in (node.key, node.value) if isinstance(node, ast.DictComp) else (node.elt,):
            yield from _local(value, bound)
        return
    for child in ast.iter_child_nodes(node):
        if not isinstance(child, _SCOPES):
            yield from _local(child, bound)


def _split_condition(test: ast.expr) -> bool:
    if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And):
        return any(_split_condition(term) for term in test.values)
    return (
        isinstance(test, ast.Compare)
        and len(test.ops) == 1
        and isinstance(test.ops[0], (ast.Eq, ast.NotEq))
        and any(
            isinstance(term, ast.Constant) and term.value in ("train", "holdout")
            for term in (test.left, *test.comparators)
        )
    )


def _writes(body: list[ast.stmt], selections: set[ast.Name]) -> set[str]:
    names = set()
    for statement in body:
        visible = set(_local(statement))
        for node in visible:
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node not in selections:
                names.add(node.id)
            if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
                if isinstance(node.value, ast.Name) and node.value in visible:
                    names.add(node.value.id)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                receiver = node.func.value
                if (
                    isinstance(receiver, ast.Name)
                    and receiver in visible
                    and node.func.attr in ("append", "extend", "add", "update")
                ):
                    names.add(receiver.id)
    return names


def _guard_names(nodes: list[ast.AST]) -> tuple[set[str], set[ast.Name]]:
    # Follow local aliases such as result["checks"] -> checks -> ok -> failures.
    bindings: dict[str, list[ast.expr]] = {}
    sources: dict[str, list[ast.Name]] = {}
    iterators: set[ast.expr] = set()
    pending = []
    for node in nodes:
        if isinstance(node, ast.comprehension):
            source = node.iter
            if isinstance(source, ast.Call) and isinstance(source.func, ast.Name):
                if source.func.id == "enumerate" and source.args:
                    source = source.args[0]
            iterators.add(source)
        elif isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values, strict=True):
                if isinstance(key, ast.Constant) and key.value == "checks":
                    pending.append(value)
        elif isinstance(node, ast.keyword) and node.arg == "checks":
            pending.append(node.value)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            for dest in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(dest, ast.Name) and isinstance(node.value, (ast.Name, ast.Attribute, ast.Subscript)):
                    sources.setdefault(dest.id, []).append(dest)
                if isinstance(dest, ast.Subscript):
                    if isinstance(dest.slice, ast.Constant) and dest.slice.value == "checks":
                        pending.append(node.value)
                    dest = dest.value
                if isinstance(dest, ast.Name):
                    bindings.setdefault(dest.id, []).append(node.value)
    names, direct = set(), set()
    while pending:
        for node in _local(pending.pop()):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                if node not in iterators:
                    direct.add(node.id)
                if node.id not in names:
                    names.add(node.id)
                    pending.extend(bindings.get(node.id, []))
    # Allow selection between existing collections used only as iteration
    # inputs. An accumulator initialized with [] or mutated in a branch
    # must still count as evidence, even when read by a comprehension.
    inputs = names - direct
    selections = {
        target
        for name, targets in sources.items()
        if name in inputs and len(targets) == len(bindings[name]) >= 2
        for target in targets
    }
    return names, selections


def check_judge(source: bytes) -> None:
    """Reject obvious split-specific checks. This cannot prove arbitrary Python correct."""
    try:
        tree = ast.parse(source, filename="judge.py")
        for scope in ast.walk(tree):
            if not isinstance(scope, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            nodes = list(_local(scope))
            guards, selections = _guard_names(nodes)
            for branch in nodes:
                if isinstance(branch, ast.If) and _split_condition(branch.test):
                    if guards & (_writes(branch.body, selections) ^ _writes(branch.orelse, selections)):
                        raise ValueError(
                            f"judge.py:{branch.lineno}: compute guard evidence on both train and holdout. "
                            "Limit only trace output to training. Fix the judge before starting an experiment."
                        )
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("Cannot parse judge.py. Check the evaluator before setup.") from exc
