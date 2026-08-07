from pathlib import Path

import uvicorn

if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent
    uvicorn.run(
        "vulnagent.main:app",
        host="0.0.0.0",
        port=7400,
        reload=True,
        reload_dirs=[str(project_root / "vulnagent")],
    )
