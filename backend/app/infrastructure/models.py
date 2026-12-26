"""The trained models, loaded once at start-up. A model that is not shipped leaves its check switched off."""

from pathlib import Path

from foresight_ml.bearings.predict import BearingModel
from foresight_ml.disks.predict import DiskModel
from foresight_ml.engines.predict import EngineModel
from foresight_ml.fleet.predict import FleetModel
from foresight_ml.tools.predict import ToolModel

LOADERS = {
    "bearings": BearingModel,
    "disks": DiskModel,
    "engines": EngineModel,
    "fleet": FleetModel,
    "tools": ToolModel,
}


def load_all(folder: Path) -> dict[str, object]:
    return {name: load(folder / name) for name, load in LOADERS.items() if (folder / name).is_dir()}
