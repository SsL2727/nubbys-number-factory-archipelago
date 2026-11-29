from enum import Enum


class ItemClassification(Enum):
    filler = 0
    progression = 1
    useful = 2
    trap = 3
    progression_skip_balancing = 4


class LocationProgressType(Enum):
    DEFAULT = 0
    PRIORITY = 1
    EXCLUDED = 2
