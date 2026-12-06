"""Single-command launcher for VISIOBENCH (serves FastAPI API + built React UI)."""

from __future__ import annotations

import os
import uvicorn


def main() -> None:
    host = os.getenv("VISIOBENCH_HOST", "0.0.0.0")
    port = int(os.getenv("PORT", os.getenv("VISIOBENCH_PORT", "8000")))
    uvicorn.run("backend.api:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
