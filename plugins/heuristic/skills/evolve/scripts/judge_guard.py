"""Check for split-specific guards and shared scored inputs without running the judge."""

import ast
from collections import Counter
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


def _seeded_batch(value: ast.expr) -> bool:
    # Only recognize a generator fed directly by the runner's reserved seed.
    # A helper called with a score could be collecting split-only failures,
    # even if a penalty and the guard both iterate over its return value.
    if not isinstance(value, ast.Call) or not isinstance(value.func, ast.Name):
        return False
    if len(value.args) + len(value.keywords) != 1 or (value.keywords and value.keywords[0].arg is None):
        return False
    seed = value.args[0] if value.args else value.keywords[0].value
    if isinstance(seed, ast.Call) and _calls(seed, "int") and not seed.keywords:
        seed = seed.args[0]
    return (
        isinstance(seed, ast.Subscript)
        and isinstance(seed.slice, ast.Constant)
        and seed.slice.value == "HEURISTIC_HOLDOUT_SEED"
        and isinstance(seed.value, ast.Attribute)
        and seed.value.attr == "environ"
        and isinstance(seed.value.value, ast.Name)
        and seed.value.value.id == "os"
    )


def _result_names(nodes: list[ast.AST], field: str, metric: set[str] | None = None) -> tuple[set[str], set[ast.Name]]:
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
                if isinstance(key, ast.Constant) and key.value == field:
                    pending.append(value)
        elif isinstance(node, ast.keyword) and node.arg == field:
            pending.append(node.value)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            for dest in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(dest, ast.Name) and (
                    isinstance(node.value, (ast.Name, ast.Attribute, ast.Subscript))
                    or (metric is not None and dest.id in metric and _seeded_batch(node.value))
                ):
                    sources.setdefault(dest.id, []).append(dest)
                if isinstance(dest, ast.Subscript):
                    if isinstance(dest.slice, ast.Constant) and dest.slice.value == field:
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
    # Allow selection between case collections used only as iteration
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


def _calls(expr: ast.AST, name: str) -> bool:
    return (
        isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id == name and len(expr.args) == 1
    )


def _bindings(nodes: list[ast.AST]) -> set[str]:
    names = {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    names.update(n.arg for n in nodes if isinstance(n, ast.arg))
    return names


def _shared_builders(tree: ast.Module) -> set[str]:
    """Recognize a fixed prefix copied before split selection and only extended before return."""
    # If a module-level fixture is rebound or manipulated, its contents may depend on the split.
    references = Counter(n.id for n in _local(tree) if isinstance(n, ast.Name))
    fixed = set()
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and isinstance(stmt.value, (ast.List, ast.Tuple)) and stmt.value.elts:
            try:
                ast.literal_eval(stmt.value)
            except (TypeError, ValueError):
                continue
            fixed.update(t.id for t in stmt.targets if isinstance(t, ast.Name) and references[t.id] == 1)
    builders = set()
    for fn in tree.body:
        if not isinstance(fn, ast.FunctionDef) or not fixed:
            continue
        body = fn.body
        if not any(isinstance(s, ast.If) and _split_condition(s.test) for s in body):
            continue
        last = body[-1]
        if not isinstance(last, ast.Return) or not isinstance(last.value, ast.Name):
            continue
        name = last.value.id
        nodes = list(_local(fn))
        if any(isinstance(n, ast.Return) and n is not last for n in nodes):
            continue
        candidates = fixed - _bindings(nodes)
        for stmt in body:
            if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1 or not _calls(stmt.value, "list"):
                continue
            src, dest = stmt.value.args[0], stmt.targets[0]
            if not isinstance(src, ast.Name) or src.id not in candidates:
                continue
            allowed = {n.value for n in nodes if isinstance(n, ast.Attribute) and n.attr in ("append", "extend")}
            uses = {n for n in nodes if isinstance(n, ast.Name) and n.id == name}
            if dest in uses and uses <= allowed | {dest, last.value} and uses & allowed:
                builders.add(fn.name)
    return builders


def _check_mean(nodes: list[ast.AST], builders: set[str], metric: set[str]) -> None:
    """Limit the check to unfiltered batches used directly in an average."""
    loops = {n.iter for n in nodes if isinstance(n, ast.For)}
    lengths = set()
    for node in nodes:
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            divisor = node.right
            if _calls(divisor, "float"):
                divisor = divisor.args[0]
            if _calls(divisor, "len"):
                lengths.add(divisor.args[0])
    builders = builders - _bindings(nodes)
    for stmt in nodes:
        if not isinstance(stmt, ast.Assign) or not isinstance(stmt.value, ast.Call) or len(stmt.targets) != 1:
            continue
        func, batch = stmt.value.func, stmt.targets[0]
        if not isinstance(func, ast.Name) or func.id not in builders:
            continue
        if not isinstance(batch, ast.Name) or batch.id not in metric:
            continue
        refs = {n for n in nodes if isinstance(n, ast.Name) and n.id == batch.id} - {batch}
        if refs & loops and refs & lengths and refs <= loops | lengths:
            raise ValueError(
                f"judge.py:{stmt.lineno}: the average includes shared cases. Use disjoint scored inputs for "
                "train and holdout. Keep common regression fixtures in unscored checks."
            )


def check_judge(source: bytes) -> bool:
    """Reject obvious split-specific checks and report an opt-in data validator."""
    try:
        tree = ast.parse(source, filename="judge.py")
        builders = _shared_builders(tree)
        for scope in ast.walk(tree):
            if not isinstance(scope, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            nodes = list(_local(scope))
            metric, _ = _result_names(nodes, "value")
            if builders:
                _check_mean(nodes, builders, metric)
            guards, selections = _result_names(nodes, "checks", metric)
            for branch in nodes:
                if isinstance(branch, ast.If) and _split_condition(branch.test):
                    if guards & (_writes(branch.body, selections) ^ _writes(branch.orelse, selections)):
                        raise ValueError(
                            f"judge.py:{branch.lineno}: compute guard evidence on both train and holdout. "
                            "Limit only trace output to training. Fix the judge before starting an experiment."
                        )
        return any(
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "heuristic_validate_inputs"
            for node in tree.body
        )
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("Cannot parse judge.py. Check the evaluator before setup.") from exc
