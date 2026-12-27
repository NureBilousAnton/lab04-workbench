import pytest

from tests.offline import build_offline_service


@pytest.fixture
def service(tmp_path):
    return build_offline_service(tmp_path)
