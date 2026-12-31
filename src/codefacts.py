"""Answer a question about one part of a project file without running or importing it."""
import ast
import json
import re
from html.parser import HTMLParser
from typing import NamedTuple


class Detail(NamedTuple):
    name: str
    kind: str
    key: str = ''


ASK = r"(?:what(?:['’]?s| is| are)|show(?: me)?|list|give me) (?:the )?"
FIELD = re.compile(ASK + r"([\w-]+|dev dependencies|title tag) (?:in|from|of) @")
SCRIPT = re.compile(ASK + r"([\w-]+) (?:script(?: command)?|command) (?:in|from) @")
FUNCTION = re.compile(r"(?:which|what) function in @ (?:computes?|calculates?|handles?|returns?) (?:the )?([\w-]+(?: [\w-]+){0,3})")
METHODS = re.compile(r'(?:what|which) methods does (?:the )?(\w+) class in @ have')
TOP = re.compile(r"(?:what (?:does @ say|@ says) (?:at the top|first)|" + ASK + r"(?:first line|title|heading) (?:in|of) @)")


def question(text, name):
    text = text.casefold().removesuffix(' please')
    if not name and text.count('readme') == 1:
        text = re.sub(r'\b(?:the )?readme\b', '@', text)
        name = 'README.md'
    if not name or text.count('@') != 1 or re.search(r'\b(?:and|then|also|run|change|edit|write|open)\b', text):
        return None
    ext = name.rpartition('.')[2].lower()
    if ext == 'md' and TOP.fullmatch(text):
        return Detail(name, 'top')
    if ext == 'json' and (found := SCRIPT.fullmatch(text)):
        return Detail(name, 'script', found[1])
    if found := FIELD.fullmatch(text):
        field = found[1].replace(' ', '')
        if ext == 'json':
            return Detail(name, 'field', field)
        if ext == 'html' and field in ('title', 'titletag'):
            return Detail(name, 'title')
        if ext == 'py' and field in ('imports', 'functions', 'classes', 'assertions'):
            return Detail(name, field)
    if ext == 'py':
        if found := FUNCTION.fullmatch(text):
            return Detail(name, 'functions', found[1])
        if found := METHODS.fullmatch(text):
            return Detail(name, 'methods', found[1])
        if re.fullmatch(r'what does (?:the )?assert(?:ion)? in @ (?:check|test)', text):
            return Detail(name, 'assertions')
        if found := re.fullmatch(r'what does @ (?:actually )?(do|test|import(?: at the top)?)', text):
            return Detail(name, {'do': 'body', 'test': 'assertions'}.get(found[1], 'imports'))


class Title(HTMLParser):
    def __init__(self):
        super().__init__()
        self.value = None
        self.titles = []

    def handle_starttag(self, tag, attrs):
        if tag == 'title':
            self.value = []

    def handle_data(self, data):
        if self.value is not None:
            self.value.append(data)

    def handle_endtag(self, tag):
        if tag == 'title' and self.value is not None:
            self.titles.append(''.join(self.value).strip())
            self.value = None


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicate keys')
    return result


def python_lines(detail, text):
    module = ast.parse(text)
    body = module.body
    if detail.kind == 'body':
        nodes = [n for n in body if isinstance(n, (ast.Expr, ast.If, ast.Assign)) and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
        label = 'At module level'
    elif detail.kind == 'assertions':
        nodes = [n for n in ast.walk(module) if isinstance(n, ast.Assert)]
        label = 'Assertions'
    elif detail.kind == 'imports':
        nodes = [n for n in body if isinstance(n, (ast.Import, ast.ImportFrom))]
        label = 'Top-level imports'
    elif detail.kind == 'classes':
        nodes = [n for n in body if isinstance(n, ast.ClassDef)]
        label = 'Classes'
    else:
        if detail.kind == 'methods':
            classes = [n for n in body if isinstance(n, ast.ClassDef) and n.name.casefold() == detail.key]
            if not classes:
                return 'No top-level class named ' + detail.key + ' is defined here.'
            if len(classes) != 1:
                return None
            body = classes[0].body
        nodes = [n for n in body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        label = 'Matching definitions'
        if detail.kind == 'functions' and detail.key:
            parts = set(re.findall(r'[^\W_]+', detail.key))
            nodes = [n for n in nodes if parts and parts.issubset(re.findall(r'[^\W_]+', n.name.casefold()))]
    if nodes:
        lines = text.replace('\r\n', '\n').replace('\r', '\n').split('\n')
        excerpts = []
        for node in nodes[:5]:
            end = node.lineno if hasattr(node, 'body') else node.end_lineno
            excerpt = '\\n'.join(lines[node.lineno - 1:end]).strip()
            excerpts.append(f'line {node.lineno}: {excerpt}')
        if len(nodes) > 5:
            excerpts.append(f'and {len(nodes) - 5} more')
        return label + ':\n' + '\n'.join(excerpts)


def answer(detail, text):
    text = text.removeprefix('\ufeff')
    if detail.kind == 'top':
        return next((line.strip() for line in text.splitlines() if line.strip()), '')
    if len(text) > 32_000:
        return None
    try:
        if detail.kind == 'title':
            parser = Title()
            parser.feed(text)
            parser.close()
            if len(parser.titles) == 1:
                return parser.titles[0]
        elif detail.kind in ('field', 'script'):
            obj = json.loads(text, object_pairs_hook=unique)
            if detail.kind == 'script' and isinstance(obj, dict):
                obj = obj.get('scripts')
            if isinstance(obj, dict):
                keys = [k for k in obj if k.casefold() == detail.key]
                if len(keys) == 1:
                    return keys[0] + ': ' + json.dumps(obj[keys[0]], ensure_ascii=False)
        else:
            return python_lines(detail, text)
    except (SyntaxError, ValueError, RecursionError):
        return None
