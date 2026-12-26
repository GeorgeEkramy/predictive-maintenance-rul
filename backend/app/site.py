"""The web app served by the API itself, for hosts that give a single container."""

from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles


class Site(StaticFiles):
    """Static files where an unknown address opens the app, which then shows its own page."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            # A missing script or API address must stay missing, not come back as a web page.
            missing_on_purpose = path.replace("\\", "/").split("/")[0] in ("api", "assets")
            if error.status_code != 404 or missing_on_purpose:
                raise
            return await super().get_response("index.html", scope)
