"""Generate individual mutations without reformatting the source."""

import ast
import io
import tokenize
from dataclasses import dataclass


OPERATORS = {
    ast.Add: ("+", "-"),
    ast.Sub: ("-", "+"),
    ast.Mult: ("*", "//"),
    ast.Div: ("/", "*"),
    ast.FloorDiv: ("//", "/"),
    ast.Mod: ("%", "//"),
    ast.Pow: ("**", "*"),
    ast.Lt: ("<", "<="),
    ast.LtE: ("<=", "<"),
    ast.Gt: (">", ">="),
    ast.GtE: (">=", ">"),
    ast.Eq: ("==", "!="),
    ast.NotEq: ("!=", "=="),
    ast.And: ("and", "or"),
    ast.Or: ("or", "and"),
}


@dataclass(frozen=True)
class Mutation:
    id: str
    line: int
    column: int
    start: int
    end: int
    original: str
    replacement: str

    def apply(self, source: str) -> str:
        if source[self.start:self.end] != self.original:
            raise ValueError("Mutation does not match the source")
        return source[:self.start] + self.replacement + source[self.end:]


def generate_mutations(source: str) -> list[Mutation]:
    tree = ast.parse(source)
    lines = io.StringIO(source).readlines()
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))

    def position(node, end=False):
        row = node.end_lineno if end else node.lineno
        byte_col = node.end_col_offset if end else node.col_offset
        col = len(lines[row - 1].encode("utf-8")[:byte_col].decode("utf-8"))
        return row, col

    def offset(pos):
        row, col = pos
        return offsets[row - 1] + col

    tokens = [
        token for token in tokenize.generate_tokens(io.StringIO(source).readline)
        if token.type in (tokenize.OP, tokenize.NAME)
    ]
    candidates = set()

    def add(start, end, original, replacement):
        candidates.add((start, end, original, replacement))

    def add_operator(op, left, right):
        pair = OPERATORS.get(type(op))
        if pair is None:
            return

        original, replacement = pair
        lower = position(left, end=True)
        upper = position(right)
        matches = [
            token for token in tokens
            if token.string == original
            and lower <= token.start
            and token.end <= upper
        ]

        if len(matches) == 1:
            token = matches[0]
            add(token.start, token.end, original, replacement)

    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp):
            add_operator(node.op, node.left, node.right)
        elif isinstance(node, ast.Compare):
            operands = [node.left, *node.comparators]
            for op, left, right in zip(node.ops, operands, operands[1:]):
                add_operator(op, left, right)
        elif isinstance(node, ast.BoolOp):
            for left, right in zip(node.values, node.values[1:]):
                add_operator(node.op, left, right)
        elif isinstance(node, ast.Constant) and type(node.value) is bool:
            add(position(node), position(node, end=True),
                str(node.value), str(not node.value))

    mutations = []
    for start, end, original, replacement in sorted(candidates):
        a, b = offset(start), offset(end)
        if source[a:b] != original:
            continue
        mutation = Mutation(
            id=f"M{len(mutations) + 1:04d}",
            line=start[0],
            column=start[1] + 1,
            start=a,
            end=b,
            original=original,
            replacement=replacement,
        )
        mutations.append(mutation)

    return mutations
