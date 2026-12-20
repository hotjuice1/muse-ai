"""Shared presets for plain RunPod prompts and ComfyUI Character Prompt Builder."""
import json
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field, StrictBool

EYES = {
    'brown': 'Natural Medium Brown (warm brown)',
    'green': 'Natural Green (muted or mixed with hazel/gold)',
    'blue': 'Natural Blue (light to deep blue)',
    'grey': 'Natural Grey (light to deep grey)',
}
PLACES = {'studio': 'in a photography studio', 'garden': 'in a botanical garden',
          'city': 'on a busy city sidewalk with storefronts', 'beach': 'on a sandy beach with gentle waves'}
LIGHT = {'soft': 'Soft ambient light', 'sun': 'Natural sunlight', 'gold': 'Golden hour light',
         'studio': 'Softbox lighting'}
OUTFIT = 'She is fully dressed in a navy jacket over a white crew-neck shirt.'

class Settings(BaseModel):
    portrait: StrictBool
    age: int = Field(default=30, strict=True, ge=18, le=90)
    hair: Literal['black','blonde','auburn','brown']
    length: Literal['Short','Shoulder length','Long'] = 'Shoulder length'
    eyes: Literal['brown','green','blue','grey'] = 'brown'
    place: Literal['studio','garden','city','beach']
    light: Literal['soft','sun','gold','studio'] = 'soft'

    def inputs(self):
        person = dict(gender='Woman', age=self.age, nationality_1='-', nationality_2='-',
                      nationality_mix=0, body_type='-', height='-', body_weight='-', waist_size='-',
                      breast_shape='-', breast_size='-', breast_cup_size='-', bum_size='-',
                      eyes_color=EYES[self.eyes], hair_color=self.hair.title(), hair_length=self.length,
                      facial_expression='Neutral')
        scene = dict(settings1=['79',0], num_people='1', artistic_style='professional photography',
                     character_sheet_render_style='comic', num_panels='4',
                     camera_lens='-', camera_horizontal_angle='-', camera_vertical_angle='-',
                     camera_shot='close-up' if self.portrait else 'medium', camera_view='front view',
                     preset_location='-', location=PLACES[self.place], time_of_day='-', weather='-',
                     season='-', light_type=LIGHT[self.light], light_quality='-',
                     prompt_prefix='Portrait of one fictional adult.', prompt_suffix=OUTFIT,
                     # Required by the deployed Scene node even for human portraits.
                     spaceship_background='-', spaceship_environment='-', spaceship_lighting='-',
                     engine_glow_intensity='moderate', scene_color_palette='None/Natural',
                     enforce_subjects_only=True)
        for i,view in enumerate(['front view','back view','right side view','front view'],1):
            scene[f'panel{i}_camera_view'] = view
            scene[f'panel{i}_camera_shot'] = 'wide' if i < 4 else 'close-up'
        return person, scene

    def prompt(self):
        person, scene = self.inputs()
        return (f"Professional {scene['camera_shot']} photograph of one fictional {self.age}-year-old "
                f"adult woman with {self.length.lower()} {self.hair} hair and {self.eyes} eyes, "
                f"{person['facial_expression'].lower()} expression, front view, {scene['location']}. "
                f"{OUTFIT} {scene['light_type']}, natural skin texture.")

    def graph(self, seed):
        if type(seed) is not int or not 0 <= seed < 2**53:
            raise ValueError('Invalid seed')
        graph = json.loads(Path(__file__).with_name('workflow.json').read_text())
        graph['79']['inputs'], graph['80']['inputs'] = self.inputs()
        # The supplied find/replace node has no find or replacement values.
        del graph['88']
        graph['45']['inputs']['text'] = ['80',0]
        graph['44']['inputs']['seed'] = seed
        graph['90']['inputs']['seed'] = seed ^ 1
        return graph
