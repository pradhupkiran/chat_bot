from app.settings_store import encrypt, decrypt, mask


def test_encrypt_roundtrip_and_not_plaintext():
    token = encrypt("sk-ant-secret-1234")
    assert "sk-ant-secret" not in token
    assert decrypt(token) == "sk-ant-secret-1234"


def test_decrypt_garbage_returns_none():
    assert decrypt("not-a-token") is None


def test_mask_shows_only_last4():
    assert mask("sk-ant-abcdefgh1234").endswith("1234")
    assert "abcdefgh" not in mask("sk-ant-abcdefgh1234")
    assert mask("") == ""
