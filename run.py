import uvicorn
import os
from app.main import app

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST", "127.0.0.1"), 
        port=int(os.getenv("PORT", "8001")),
        reload=os.getenv("ENVIRONMENT", "development") == "development",
        log_level="info"
    )
