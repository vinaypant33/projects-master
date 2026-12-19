import pytest

from churnlens.db import build


@pytest.fixture(scope="session")
def conn():
    """A smaller simulated warehouse shared by the tests (read-only)."""
    c = build(n_customers=1200, months=20, seed=5)
    yield c
    c.close()
