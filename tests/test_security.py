from app.core.security import ApiKeyService


def test_generated_api_key_can_be_verified() -> None:
    pepper = "test-pepper-with-at-least-thirty-two-characters"
    api_key = ApiKeyService.generate()
    api_key_hash = ApiKeyService.hash(api_key, pepper)

    assert api_key.startswith("em_")
    assert len(api_key_hash) == 64
    assert ApiKeyService.verify(api_key, api_key_hash, pepper)
    assert not ApiKeyService.verify("em_wrong", api_key_hash, pepper)


def test_api_key_prefix_does_not_expose_full_key() -> None:
    api_key = "em_abcdefghijklmnopqrstuvwxyz0123456789"

    assert ApiKeyService.visible_prefix(api_key) == api_key[:12]
    assert ApiKeyService.visible_prefix(api_key) != api_key
