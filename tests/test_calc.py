import pytest

from local_agent_tools.calc import CalcError, calculate


@pytest.mark.parametrize("expr,expected", [
    ("1 + 2 * 3", "7"),
    ("(3.5 + 2) * 4", "22"),
    ("2 ** 10", "1024"),
    ("2 ^ 10", "1024"),
    ("10 / 4", "2.5"),
    ("10 // 3", "3"),
    ("10 % 3", "1"),
    ("-5 + +2", "-3"),
    ("sqrt(16) + abs(-2)", "6"),
    ("round(3.14159, 2)", "3.14"),
    ("max(1, 5, 3) - min(4, 2)", "3"),
    ("factorial(5)", "120"),
    ("0.1 + 0.2", "0.3"),
    ("pi * 2", "6.28318530718"),
    ("17.5 / 100 * 2480", "434"),
])
def test_valid(expr, expected):
    assert calculate(expr) == expected


@pytest.mark.parametrize("expr", [
    "__import__('os').system('echo hi')",
    "open('/etc/passwd')",
    "().__class__",
    "x + 1",
    "'a' * 3",
    "True + 1",
    "lambda: 1",
    "[1, 2, 3]",
    "1 if 1 else 2",
    "sqrt(-1)",
    "1 / 0",
    "9 ** 9 ** 9",
    "10 ** 100000",
    "factorial(100000)",
    "",
    "   ",
    "1 +",
    "a" * 300,
    "sqrt(x=4)",
    "abs.__call__(1)",
    "(-8) ** 0.5",
    "(-1) ^ (1/3)",
])
def test_rejected(expr):
    with pytest.raises(CalcError):
        calculate(expr)
