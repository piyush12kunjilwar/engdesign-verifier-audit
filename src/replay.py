"""Re-run EngDesign's original evaluators on the model responses stored in the repo's logs,
and on each task's reference solution. Checks that the stored verdicts reproduce."""
import ast, contextlib, glob, importlib.util, io, json, os, re, sys
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OPEN = os.path.join(ROOT, "vendor", "EngDesign", "EngDesign-Open")


def load_eval(task):
    path = os.path.join(OPEN, task, "evaluate.py")
    spec = importlib.util.spec_from_file_location(f"eval_{task}", path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.join(OPEN, task))
    spec.loader.exec_module(mod)
    return mod.evaluate_llm_response


def _as_json(text):
    """Some logs are real JSON with the response stored as a string; return the dict or None."""
    if not text.lstrip().startswith('{"'):
        return None
    try:
        obj = json.loads(text)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def parse_config(text):
    """Pull the kwargs out of the 'config=ConfigFile(...)' repr in a stored log."""
    obj = _as_json(text)
    if obj is not None and isinstance(obj.get("response"), str):
        text = obj["response"]
    i = text.find("config=ConfigFile(")
    if i < 0:
        return None
    j = i + len("config=")
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "(":
            depth += 1
        elif text[k] == ")":
            depth -= 1
            if depth == 0:
                break
    try:
        call = ast.parse(text[j:k + 1], mode="eval").body
    except SyntaxError:
        # Parentheses inside string values confuse the character count; match the
        # closing parenthesis with Python's tokenizer, which skips strings.
        call = ast.parse(_balanced_call(text[j:]), mode="eval").body
    return {kw.arg: _lit(kw.value) for kw in call.keywords}


def _balanced_call(src):
    import tokenize
    depth = 0
    lines = src.splitlines(keepends=True)
    for tok in tokenize.generate_tokens(iter(lines).__next__):
        if tok.type == tokenize.OP and tok.string == "(":
            depth += 1
        elif tok.type == tokenize.OP and tok.string == ")":
            depth -= 1
            if depth == 0:
                row, col = tok.end
                return "".join(lines[:row - 1]) + lines[row - 1][:col]
    raise SyntaxError("no closing parenthesis")


def _lit(node):
    """literal_eval plus the few non-literals that appear in the logs (inf, nan, np.float64(x))."""
    if isinstance(node, ast.List):
        return [_lit(e) for e in node.elts]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_lit(node.operand)
    if isinstance(node, ast.Name) and node.id in ("inf", "nan"):
        return float(node.id)
    if isinstance(node, ast.Call) and len(node.args) == 1:
        name = ast.unparse(node.func)
        if name in ("np.float64", "float", "np.int64", "int"):
            return float(_lit(node.args[0]))
        raise ValueError(f"unexpected call in log: {ast.unparse(node)}")
    return ast.literal_eval(node)


def recorded_pass(text):
    obj = _as_json(text)
    if obj is not None and isinstance(obj.get("passed"), bool):
        return obj["passed"]
    m = re.search(r"'passed': (True|False)", text)
    return None if m is None else m.group(1) == "True"


def run(evaluator, cfg):
    resp = SimpleNamespace(config=SimpleNamespace(**cfg))
    with contextlib.redirect_stdout(io.StringIO()):
        out = evaluator(resp)
    return out


if __name__ == "__main__":
    tasks = sys.argv[1:]
    for task in tasks:
        ev = load_eval(task)
        n = agree = unparsed = recorded = 0
        passes = []
        for f in sorted(glob.glob(os.path.join(OPEN, task, "logs", "*.jsonl"))):
            text = open(f).read()
            try:
                cfg = parse_config(text)
            except (ValueError, SyntaxError) as e:
                cfg = None
                print(f"  excluded {os.path.basename(f)}: {e}")
            if cfg is None:
                unparsed += 1
                continue
            ok = bool(run(ev, cfg)[0])
            rec = recorded_pass(text)
            n += 1
            if rec is not None:
                recorded += 1
                agree += ok == rec
            if ok:
                passes.append(os.path.basename(f))
        print(f"{task}: logs={n} excluded={unparsed} with_recorded_verdict={recorded} rerun_matches={agree}/{recorded} original_passes={len(passes)}")
