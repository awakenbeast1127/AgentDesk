from backend.app.agents.orchestrator import _clean_schema


def test_clean_schema_preserves_arbitrary_property_names():
    schema = {
        "type": "object",
        "properties": {
            "expression": {"type": "string", "title": "Expression"},
        },
        "required": ["expression"],
        "title": "calculateArguments",
    }

    cleaned = _clean_schema(schema)

    assert cleaned["properties"]["expression"]["type"] == "string"
    assert cleaned["required"] == ["expression"]


def test_clean_schema_removes_required_names_without_properties():
    schema = {
        "type": "object",
        "properties": {"expression": {"type": "string"}},
        "required": ["expression", "missing"],
    }

    cleaned = _clean_schema(schema)

    assert cleaned["required"] == ["expression"]
