import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "lib"))
import uvicorn
from server import app
uvicorn.run(app, host="0.0.0.0", port=8765, reload=False)
