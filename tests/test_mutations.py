import ast
import unittest

from test_suite_auditor.mutations import generate_mutations


class MutationTests(unittest.TestCase):
    def test_comparison_boundary(self):
        source = "def eligible(age):\n    return age >= 18\n"
        mutations = generate_mutations(source)
        self.assertEqual(len(mutations), 1)
        self.assertEqual(mutations[0].apply(source), source.replace(">=", ">"))

    def test_arithmetic(self):
        source = "result = price * quantity + fee\n"
        mutations = generate_mutations(source)
        self.assertEqual(
            [m.apply(source) for m in mutations],
            ["result = price // quantity + fee\n",
             "result = price * quantity - fee\n"],
        )

    def test_boolean_operations(self):
        source = "result = a and b and True\n"
        mutations = generate_mutations(source)
        self.assertEqual(len(mutations), 3)
        self.assertEqual([m.original for m in mutations], ["and", "and", "True"])
        self.assertEqual(mutations[-1].apply(source), "result = a and b and False\n")

    def test_chained_comparison(self):
        source = "result = 0 < x <= 10\n"
        self.assertEqual(
            [m.apply(source) for m in generate_mutations(source)],
            ["result = 0 <= x <= 10\n", "result = 0 < x < 10\n"],
        )

    def test_nested_multiline_expression(self):
        source = "x = (\n    (a + b) *\n    (c - d)\n)\n"
        mutations = generate_mutations(source)
        self.assertEqual([m.original for m in mutations], ["+", "*", "-"])
        for mutation in mutations:
            ast.parse(mutation.apply(source))

    def test_comments_and_strings_are_preserved(self):
        source = '# True + False\nmessage = "a >= b"\nx = 2 + 3  # keep\n'
        mutations = generate_mutations(source)
        self.assertEqual(len(mutations), 1)
        self.assertEqual(mutations[0].apply(source), source.replace("2 + 3", "2 - 3"))

    def test_unicode_columns(self):
        source = "café = 2 + 3\n"
        mutation, = generate_mutations(source)
        self.assertEqual(mutation.column, 10)
        self.assertEqual(mutation.apply(source), "café = 2 - 3\n")

    def test_non_newline_unicode_separator(self):
        source = 'message = "a\u2028b"\nx = 2 + 3\n'
        mutation, = generate_mutations(source)
        self.assertEqual(mutation.line, 2)
        self.assertEqual(mutation.apply(source), source.replace("2 + 3", "2 - 3"))

    def test_ids_are_stable(self):
        source = "x = a + b > c\n"
        first = generate_mutations(source)
        self.assertEqual(first, generate_mutations(source))
        self.assertEqual([m.id for m in first], ["M0001", "M0002"])

    def test_source_mismatch(self):
        mutation, = generate_mutations("x = a + b\n")
        with self.assertRaises(ValueError):
            mutation.apply("x = a * b\n")

    def test_no_candidates(self):
        self.assertEqual(generate_mutations("print('hello')"), [])

    def test_invalid_source(self):
        with self.assertRaises(SyntaxError):
            generate_mutations("def f(:")


if __name__ == "__main__":
    unittest.main()
