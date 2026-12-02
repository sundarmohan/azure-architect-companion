from __future__ import annotations

from pathlib import Path

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles


class SpaStaticFiles(StaticFiles):
    def __init__(self, directory: Path) -> None:
        super().__init__(directory=str(directory), html=True, check_dir=True)

    async def get_response(self, path: str, scope: dict) -> Response:
        if path.split("/", 1)[0] in {"api", "health"}:
            raise HTTPException(404)
        return await super().get_response(path, scope)

