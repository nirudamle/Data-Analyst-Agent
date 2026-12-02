import express from "express";
import cors from "cors";
import multer from "multer";
import mongoose from "mongoose";
import dotenv from "dotenv";

dotenv.config();

const app = express();
app.use(cors({ origin: "http://localhost:5173" }));
app.use(express.json());

const upload = multer({ storage: multer.memoryStorage() });
const AGENT = process.env.AGENT_URL;

// ---- Database ----
await mongoose.connect(process.env.MONGO_URI);
console.log("MongoDB connected");

const Dataset = mongoose.model("Dataset", new mongoose.Schema({
  datasetId: String,
  filename: String,
  rows: Number,
  columns: [String],
  hasDictionary: { type: Boolean, default: false },
  createdAt: { type: Date, default: Date.now },
}));

const Message = mongoose.model("Message", new mongoose.Schema({
  datasetId: String,
  question: String,
  answer: String,
  code: String,
  attempts: Number,
  createdAt: { type: Date, default: Date.now },
}));

// ---- Routes ----
app.post("/api/upload", upload.single("file"), async (req, res) => {
  try {
    const form = new FormData();
    form.append("file", new Blob([req.file.buffer]), req.file.originalname);

    const r = await fetch(`${AGENT}/upload`, { method: "POST", body: form });
    const data = await r.json();
    if (!r.ok) return res.status(r.status).json(data);

    await Dataset.create({
      datasetId: data.dataset_id,
      filename: req.file.originalname,
      rows: data.rows,
      columns: data.columns,
    });
    res.json(data);
  } catch (e) {
    res.status(500).json({ detail: "Agent service is not reachable" });
  }
});

app.post("/api/ask", async (req, res) => {
  try {
    const r = await fetch(`${AGENT}/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req.body),
    });
    const data = await r.json();
    if (!r.ok) return res.status(r.status).json(data);

    await Message.create({
      datasetId: req.body.dataset_id,
      question: req.body.question,
      answer: data.answer,
      code: data.code,
      attempts: data.attempts,
    });
    res.json(data);
  } catch (e) {
    res.status(500).json({ detail: "Agent service is not reachable" });
  }
});

app.get("/api/history/:datasetId", async (req, res) => {
  const messages = await Message.find({ datasetId: req.params.datasetId }).sort({ createdAt: 1 });
  res.json(messages);
});

app.get("/api/datasets", async (req, res) => {
  res.json(await Dataset.find().sort({ createdAt: -1 }));
});

app.post("/api/dictionary/:id", upload.single("file"), async (req, res) => {
  try {
    const form = new FormData();
    form.append("file", new Blob([req.file.buffer]), req.file.originalname);
    const r = await fetch(`${AGENT}/dictionary/${req.params.id}`, { method: "POST", body: form });
    const data = await r.json();
    if (r.ok) await Dataset.updateOne({ datasetId: req.params.id }, { hasDictionary: true });
    res.status(r.status).json(data);
  } catch (e) {
    res.status(500).json({ detail: "Agent service is not reachable" });
  }
});

app.listen(process.env.PORT, () => console.log(`Express running on port ${process.env.PORT}`));