from contextlib import asynccontextmanager

from fastapi import FastAPI

from APP.database.database import connecter, initialiser
from APP.router import router
from APP.bilan import router as bilan_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    conn = connecter()
    try:
        initialiser(conn)
        yield
    finally:
        conn.close()


app = FastAPI(lifespan=lifespan)
app.include_router(router)
app.include_router(bilan_router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
