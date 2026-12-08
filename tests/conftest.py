import pytest
import relate

from onewayout.build import REGIONS


@pytest.fixture(scope="module")
def db():
    conn = relate.connect(str(REGIONS["berkeley"]["store"]))
    yield conn
    conn.close()
