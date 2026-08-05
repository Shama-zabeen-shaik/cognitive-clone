from __future__ import annotations

import pytest

from app.data.synthetic_generator import generate_canonical_dataframe
from app.schemas.feature_schema import load_feature_schema
from app.storage.db import init_db


@pytest.fixture(autouse=True)
def temp_db(tmp_path):
    path = tmp_path / "test.db"
    init_db(str(path))
    yield path


@pytest.fixture
def schema():
    return load_feature_schema()


@pytest.fixture
def synthetic_df():
    return generate_canonical_dataframe(n_participants=6, sessions_per_participant=2, seed=123)
