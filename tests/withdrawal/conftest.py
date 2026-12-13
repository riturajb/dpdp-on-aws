"""Set-up for the live withdrawal tests (T26 and T27).

published: makes sure the current notice is published in the target account before the first
           consent is sent, as for the Release 4 tests (tests/consent/conftest.py).
"""
import pytest

from tools import notice, register


@pytest.fixture(scope="session")
def published(target_session) -> str:
    version, _ = notice.publish(target_session, notice.build(register.load()))
    return version
