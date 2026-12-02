import io
import uuid
import pandas as pd
from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel
from agent import answer_question

app = FastAPI(title="Data Analyst Agent")

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

datasets = {}  # dataset_id -> DataFrame (kept in memory for now)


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
    df = datasets.get(req.dataset_id)
    if df is None:
        raise HTTPException(status_code=404, detail="Dataset not found. Upload first.")
    return answer_question(df, req.question)