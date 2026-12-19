import pytest

from dfp.data import generate


@pytest.fixture(scope="session")
def small():
    """Two sites x two SKUs x 200 days: enough history for every lag, fast to fit."""
    return generate(n_skus=2, sites=("north", "south"), days=200, seed=7)
