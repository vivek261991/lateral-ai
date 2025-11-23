import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from lateral_engine import LateralEngine

app = FastAPI(title="Lateral Native API")
engine = LateralEngine()

class ThoughtInput(BaseModel):
    text: str

class ThoughtResponse(BaseModel):
    id: str
    text: str
    timestamp: Optional[str] = None
    score: Optional[float] = 0.0

class SaveResponse(BaseModel):
    id: str
    related: List[ThoughtResponse]

@app.post("/thought", response_model=SaveResponse)
def save_thought(input: ThoughtInput):
    thought_id = engine.save_thought(input.text)
    if not thought_id:
        raise HTTPException(status_code=400, detail="Invalid thought text")

    # Retrieve related context (excluding self)
    related = engine.retrieve_related(input.text, n_results=3, exclude_id=thought_id)

    return {
        "id": thought_id,
        "related": related
    }

@app.get("/search", response_model=List[ThoughtResponse])
def search_thoughts(q: str):
    return engine.retrieve_related(q, n_results=5)

@app.get("/summary")
def get_summary():
    return engine.get_30_day_category_summary()

@app.get("/category/{category}", response_model=List[ThoughtResponse])
def get_category(category: str):
    return engine.retrieve_by_category(category)

if __name__ == "__main__":
    # Run on 0.0.0.0 to allow local network access (e.g. from mobile)
    uvicorn.run(app, host="0.0.0.0", port=8000)
