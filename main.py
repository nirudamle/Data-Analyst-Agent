import io
import uuid
import pandas as pd
from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel
import json
from fastapi.responses import StreamingResponse
from agent import answer_question, stream_question

app = FastAPI(title="Data Analyst Agent")

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

datasets = {}  # dataset_id -> DataFrame (kept in memory for now)

import os
os.makedirs("uploads", exist_ok=True)

from rag import build_index

indexes = {}  # dataset_id -> Chroma collection (in memory)

def get_index(dataset_id):
    """Return the dictionary index, rebuilding it from disk after a restart."""
    if dataset_id in indexes:
        return indexes[dataset_id]
    path = f"uploads/{dataset_id}.dict.txt"
    if os.path.exists(path):
        indexes[dataset_id] = build_index(open(path, encoding="utf-8").read())
        return indexes[dataset_id]
    return None

def load_dataset(dataset_id):
    if dataset_id in datasets:
        return datasets[dataset_id]
    path = f"uploads/{dataset_id}.csv"
    if os.path.exists(path):
        datasets[dataset_id] = pd.read_csv(path)
        return datasets[dataset_id]
    return None

@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file")
    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception:
        raise HTTPException(status_code=400, detail="Could not read this CSV")

    dataset_id = str(uuid.uuid4())[:8]
    datasets[dataset_id] = df
    df.to_csv(f"uploads/{dataset_id}.csv", index=False)
    return {
        "dataset_id": dataset_id,
        "rows": len(df),
        "columns": list(df.columns),
    }


class AskRequest(BaseModel):
    dataset_id: str
    question: str


@app.post("/ask")
def ask(req: AskRequest):
    df = load_dataset(req.dataset_id)
    if df is None:
        raise HTTPException(status_code=404, detail="Dataset not found. Upload first.")
    return answer_question(df, req.question, get_index(req.dataset_id))

@app.post("/dictionary/{dataset_id}")
async def upload_dictionary(dataset_id: str, file: UploadFile = File(...)):
    if load_dataset(dataset_id) is None:
        raise HTTPException(status_code=404, detail="Dataset not found. Upload it first.")
    text = (await file.read()).decode("utf-8", errors="ignore")
    chunks = [c for c in text.split("\n") if c.strip()]
    if not chunks:
        raise HTTPException(status_code=400, detail="The dictionary file is empty")
    with open(f"uploads/{dataset_id}.dict.txt", "w", encoding="utf-8") as f:
        f.write(text)
    indexes[dataset_id] = build_index(text)
    return {"chunks": len(chunks)}

@app.post("/ask/stream")
def ask_stream(req: AskRequest):
    df = load_dataset(req.dataset_id)
    if df is None:
        raise HTTPException(status_code=404, detail="Dataset not found. Upload first.")
    index = get_index(req.dataset_id)

    def events():
        try:
            for evt in stream_question(df, req.question, index):
                yield f"data: {json.dumps(evt)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'detail': str(e)[:200]})}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
@app.get("/preview/{dataset_id}")
def preview(dataset_id: str):
    df = load_dataset(dataset_id)
    if df is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return {
        "columns": list(df.columns),
        "rows": df.head(5).fillna("").astype(str).to_dict(orient="records"),
    }