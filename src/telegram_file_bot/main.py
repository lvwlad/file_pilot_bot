from fastapi import FastAPI
from telegram_file_bot.api.v1.files import router
from fastapi.staticfiles import StaticFiles
import uvicorn

app = FastAPI()
app.include_router(router)
app.mount('/static', StaticFiles(directory='./static', html=True))

if __name__ == "__main__":
    uvicorn.run("main:app", port=5000, log_level="info")
