import json
import os
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
import httpx

app = FastAPI()


class AnalyzeRequest(BaseModel):
    text: str


@app.get("/")
def home():
    path = "index.html" if os.path.exists("index.html") else "static/index.html"
    return FileResponse(path)


@app.get("/proxy")
async def proxy(url: str):
    async with httpx.AsyncClient(follow_redirects=True, timeout=15.0) as client:
        r = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
        return Response(content=r.text, media_type="text/html")


@app.post("/api/analyze")
async def analyze_page(req: AnalyzeRequest):
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        raise HTTPException(status_code=503, detail="GEMINI_API_KEY not configured.")

    endpoint = (
        "https://googleapis.com"
        f"gemini-2.5-flash:generateContent?key={api_key}"
    )
    prompt = (
        "Analyze this scraped webpage content and reply ONLY with valid JSON containing two keys: "
        '"summary" (2 concise, helpful sentences describing what the page is about) and '
        '"category" (a 1-3 word topic label like History, Technology, Education, or E-Commerce).\n\n'
        f"{req.text[:4000]}"
    )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                endpoint,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(raw_text)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Gemini API error: {str(e)}")

