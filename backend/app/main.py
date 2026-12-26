from backend.app.api.v1.routes import api as api
from backend.app.core.config import DATA, settings
from backend.app.core.http import launch
from backend.app.core.logging import configure


def start():
    configure()
    DATA.mkdir(exist_ok=True, parents=True)
    launch(api, settings.port)
