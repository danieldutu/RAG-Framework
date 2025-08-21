import pytest


@pytest.mark.parametrize("n", [1, 2, 3])
def test_addition(n):
    assert n + 1 == 1 + n
