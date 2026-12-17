import uuid
from datetime import UTC, datetime

import pytest

from app.core.errors import BadRequest
from app.core.pagination import decode_cursor, encode_cursor


def test_cursor_round_trips() -> None:
    stamp, row_id = datetime(2026, 12, 18, 9, 30, 1, 123456, tzinfo=UTC), uuid.uuid4()
    assert decode_cursor(encode_cursor(stamp, row_id)) == (stamp, row_id)


@pytest.mark.parametrize("bad", ["", "not-base64!", "YWJj", "Zm9vfGJhcg"])
def test_invalid_cursor_is_a_bad_request(bad: str) -> None:
    with pytest.raises(BadRequest):
        decode_cursor(bad)
