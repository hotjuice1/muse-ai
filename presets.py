"""Presets shared with Vue, sourced from Character Prompt Builder 2.4.1."""

import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).parent
CAT = json.loads((ROOT / "ui/src/catalog.json").read_text(encoding="utf-8"))
SEPARATES = ("tops", "tops_color", "pants", "pants_color")
DRESS = ("dresses", "dresses_color")


def options(group, values, fields=None):
    """Reject unknown or incompatible fields before incurring GPU costs."""
    schema = CAT[group]
    fields = fields or tuple(schema)
    if set(values) - set(fields):
        raise ValueError("Неизвестный или несовместимый параметр")
    result = {}
    for key in fields:
        item = schema[key]
        if key == "age":
            value = values.get(key, item["initial"])
            valid = type(value) is int and item["min"] <= value <= item["max"]
        else:
            value = values.get(key, next(iter(item["options"])))
            valid = isinstance(value, str) and value in item["options"]
        if not valid:
            raise ValueError("Проверьте поле «" + item["title"] + "»")
        result[key] = value
    return result


def outfit(values):
    keys = DRESS if "dresses" in values else SEPARATES
    return options("fashion", values, keys)


def portrait_scene():
    return options(
        "scene",
        {
            "preset_location": "in a minimalist white-walled room",
            "camera_shot": "close-up",
            "light_type": "Softbox lighting",
        },
    )


@dataclass(frozen=True)
class Settings:
    person: dict
    fashion: dict
    scene: dict
    portrait: bool
    reference: bytes | None = None

    @classmethod
    def character(cls, appearance):
        return cls(options("person", appearance), outfit({}), portrait_scene(), True)

    @classmethod
    def photo(cls, appearance, clothing, scene, reference):
        return cls(
            options("person", appearance),
            outfit(clothing),
            options("scene", scene),
            False,
            reference,
        )

    def inputs(self):
        person = dict(
            gender="Woman",
            nationality_2="-",
            nationality_mix=0,
            height="-",
            body_weight="-",
            waist_size="-",
            breast_shape="-",
            breast_size="-",
            breast_cup_size="-",
            bum_size="-",
            facial_expression="Neutral",
            **self.person,
        )
        fashion = dict.fromkeys(CAT["fashionKeys"], "-")
        fashion.update(self.fashion, settings_in=["79", 0])
        scene = dict(
            settings1=["81", 0],
            num_people="1",
            character_sheet_render_style="comic",
            num_panels="4",
            camera_lens="-",
            camera_horizontal_angle="-",
            camera_vertical_angle="-",
            camera_view="front view",
            location="",
            light_quality="-",
            prompt_prefix="One fictional adult woman, fully clothed.",
            prompt_suffix="Natural skin texture. The outfit is opaque and fully covers the torso.",
            spaceship_background="-",
            spaceship_environment="-",
            spaceship_lighting="-",
            engine_glow_intensity="moderate",
            scene_color_palette="None/Natural",
            enforce_subjects_only=True,
            **self.scene,
        )
        for i, view in enumerate(
            ["front view", "back view", "right side view", "front view"], 1
        ):
            scene[f"panel{i}_camera_view"] = view
            scene[f"panel{i}_camera_shot"] = "wide" if i < 4 else "close-up"
        return person, fashion, scene

    def graph(self, seed):
        if type(seed) is not int or not 0 <= seed < 2**53:
            raise ValueError("Invalid seed")
        graph = json.loads((ROOT / "workflow.json").read_text())
        person, fashion, scene = self.inputs()
        graph["79"]["inputs"] = person
        graph["81"] = {
            "class_type": "Character Prompt Builder Female Fashion",
            "inputs": fashion,
        }
        graph["80"]["inputs"] = scene
        del graph["88"]
        graph["45"]["inputs"]["text"] = ["80", 0]
        graph["44"]["inputs"]["seed"] = seed
        graph["90"]["inputs"]["seed"] = seed ^ 1
        graph["65"]["inputs"]["text"] += (
            ", nudity, bare chest, see-through clothing, multiple people"
        )
        if not self.portrait:
            # Do not impose the close-up studio pose on a wider shot.
            for key in ("67", "72", "73", "74"):
                del graph[key]
            graph["47"]["inputs"]["model"] = ["97", 0]
            if self.reference is not None:
                # LoadImage outputs inverse alpha as the noise mask. Exterior is regenerated.
                del graph["41"]
                graph["100"] = {
                    "class_type": "LoadImage",
                    "inputs": {"image": "face.png"},
                }
                graph["101"] = {
                    "class_type": "VAEEncode",
                    "inputs": {"pixels": ["100", 0], "vae": ["40", 0]},
                }
                graph["102"] = {
                    "class_type": "SetLatentNoiseMask",
                    "inputs": {"samples": ["101", 0], "mask": ["100", 1]},
                }
                graph["44"]["inputs"]["latent_image"] = ["102", 0]
                graph["90"]["inputs"]["denoise"] = 0.12
        return graph
