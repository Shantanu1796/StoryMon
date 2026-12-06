from app.core.security import create_access_token, decode_access_token


def test_access_token_round_trip_preserves_version():
    token = create_access_token("user-123", token_version=4)
    access = decode_access_token(token)
    assert access.subject == "user-123"
    assert access.version == 4
