"""Optional offline check against a local checkout of Character Prompt Builder 2.4.1.
Put its parent on PYTHONPATH with the checkout named museplugin.
"""

from museplugin.node_defs import female_fashion, female_person, scene

from presets import CAT, Settings


def check(settings):
    graph = settings.graph(42)
    previous = None
    for module, key, group in (
        (female_person, "79", "person"),
        (female_fashion, "81", "fashion"),
        (scene, "80", "scene"),
    ):
        node = graph[key]
        cls = module.NODE_CLASS_MAPPINGS[node["class_type"]]
        spec = cls.INPUT_TYPES()
        schema = spec["required"] | spec["optional"]
        values = node["inputs"].copy()
        assert set(spec["required"]) <= set(values) <= set(schema)
        for field, field_spec in CAT[group].items():
            if "options" in field_spec:
                assert set(field_spec["options"]) <= set(schema[field][0]), field
            else:
                assert (
                    field_spec["min"] == schema[field][1]["min"]
                    and field_spec["max"] == schema[field][1]["max"]
                )
        for field, val in values.items():
            variants = schema[field][0]
            if isinstance(variants, list):
                assert val in variants, (field, val)
            if variants == "PM_SETTINGS":
                values[field] = previous
        previous = getattr(cls(), cls.FUNCTION)(**values)[0]
    return previous


if __name__ == "__main__":
    base = Settings.character(
        {
            "hair_color": "Auburn",
            "eyes_color": "Natural Green (muted or mixed with hazel/gold)",
        }
    )
    for shot in [
        base,
        Settings.photo(
            base.person,
            {"dresses": "Midi dress", "dresses_color": "Emerald"},
            {},
            b"face",
        ),
        Settings.photo(
            base.person,
            {
                "tops": "Sweater",
                "tops_color": "Emerald",
                "pants": "Jeans",
                "pants_color": "Blue",
            },
            {},
            None,
        ),
    ]:
        prompt = check(shot)
        print(prompt)
        assert "nude" not in prompt.lower()
        for v in shot.fashion.values():
            assert v.lower() in prompt.lower(), v
