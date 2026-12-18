from fastapi import FastAPI

app = FastAPI(title="Meeting Room Booking API")


@app.get("/api/v1/health", tags=["system"])
async def health():
    return {"status": "ok"}