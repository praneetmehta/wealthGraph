from app.services.registry import registry


def test_registry_discovers_liability():
    registry.discover_modules(force=True)
    assert "liability" in registry.registered_types
    assert "cash" in registry.registered_types
    assert "real_estate" in registry.registered_types
    module = registry.get_module("liability")
    assert module.asset_type == "liability"
    schema = module.get_input_schema()
    assert len(schema) == 2
    fields = {f["field"] for f in schema}
    assert "name" in fields
    assert "amount" in fields


def test_discover_modules_is_idempotent():
    registry.discover_modules(force=True)
    count_after_first = len(registry.registered_types)
    registry.discover_modules()
    assert len(registry.registered_types) == count_after_first
