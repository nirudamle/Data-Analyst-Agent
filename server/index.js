import express from "express";
import cors from "cors";
import multer from "multer";
import mongoose from "mongoose";
import bcrypt from "bcryptjs";
import jwt from "jsonwebtoken";
import dotenv from "dotenv";

dotenv.config();

const app = express();
app.use(cors({ origin: "http://localhost:5173" }));
app.use(express.json());

const upload = multer({ storage: multer.memoryStorage() });
const AGENT = process.env.AGENT_URL;
const JWT_SECRET = process.env.JWT_SECRET;
if (!JWT_SECRET) throw new Error("JWT_SECRET is missing in .env");

await mongoose.connect(process.env.MONGO_URI);
console.log("MongoDB connected");

// ---------- Models ----------
const User = mongoose.model("User", new mongoose.Schema({
  email: { type: String, unique: true, required: true },
  passwordHash: String,
  createdAt: { type: Date, default: Date.now },
}));

const Dataset = mongoose.model("Dataset", new mongoose.Schema({
  userId: String,
  datasetId: String,
  filename: String,
  rows: Number,
  columns: [String],
  hasDictionary: { type: Boolean, default: false },
  createdAt: { type: Date, default: Date.now },
}));

const Message = mongoose.model("Message", new mongoose.Schema({
  userId: String,
  datasetId: String,
  question: String,
  answer: String,
  code: String,
  attempts: Number,
  createdAt: { type: Date, default: Date.now },
}));

// ---------- Auth ----------
const sign = (user) => jwt.sign({ id: user._id.toString() }, JWT_SECRET, { expiresIn: "7d" });

function auth(req, res, next) {
  const h = req.headers.authorization || "";
  const token = h.startsWith("Bearer ") ? h.slice(7) : null;
  if (!token) return res.status(401).json({ detail: "Please log in" });
  try {
    req.userId = jwt.verify(token, JWT_SECRET).id;
    next();
  } catch {
    res.status(401).json({ detail: "Session expired. Please log in again." });
  }
}

// Only let a user touch datasets they own
async function owns(req, res, next) {
  const id = req.params.id || req.body?.dataset_id;
  const d = await Dataset.findOne({ datasetId: id, userId: req.userId });
  if (!d) return res.status(404).json({ detail: "Dataset not found" });
  next();
}

app.post("/api/signup", async (req, res) => {
  const { email, password } = req.body || {};
  if (!email || !/^\S+@\S+\.\S+$/.test(email))
    return res.status(400).json({ detail: "Enter a valid email" });
  if (!password || password.length < 6)
    return res.status(400).json({ detail: "Password must be at least 6 characters" });
  if (await User.findOne({ email: email.toLowerCase() }))
    return res.status(400).json({ detail: "An account with this email already exists" });
  const user = await User.create({
    email: email.toLowerCase(),
    passwordHash: await bcrypt.hash(password, 10),
  });
  res.json({ token: sign(user), email: user.email });
});

app.post("/api/login", async (req, res) => {
  const { email, password } = req.body || {};
  const user = await User.findOne({ email: (email || "").toLowerCase() });
  if (!user || !(await bcrypt.compare(password || "", user.passwordHash)))
    return res.status(401).json({ detail: "Wrong email or password" });
  res.json({ token: sign(user), email: user.email });
});

// ---------- Datasets ----------
app.get("/api/datasets", auth, async (req, res) => {
  res.json(await Dataset.find({ userId: req.userId }).sort({ createdAt: -1 }));
});

app.post("/api/upload", auth, upload.single("file"), async (req, res) => {
  try {
    const form = new FormData();
    form.append("file", new Blob([req.file.buffer]), req.file.originalname);
    const r = await fetch(`${AGENT}/upload`, { method: "POST", body: form });
    const data = await r.json();
    if (!r.ok) return res.status(r.status).json(data);
    await Dataset.create({
      userId: req.userId,
      datasetId: data.dataset_id,
      filename: req.file.originalname,
      rows: data.rows,
      columns: data.columns,
    });
    res.json(data);
  } catch {
    res.status(500).json({ detail: "Agent service is not reachable" });
  }
});

app.post("/api/dictionary/:id", auth, owns, upload.single("file"), async (req, res) => {
  try {
    const form = new FormData();
    form.append("file", new Blob([req.file.buffer]), req.file.originalname);
    const r = await fetch(`${AGENT}/dictionary/${req.params.id}`, { method: "POST", body: form });
    const data = await r.json();
    if (r.ok) await Dataset.updateOne({ datasetId: req.params.id }, { hasDictionary: true });
    res.status(r.status).json(data);
  } catch {
    res.status(500).json({ detail: "Agent service is not reachable" });
  }
});

app.get("/api/preview/:id", auth, owns, async (req, res) => {
  try {
    const r = await fetch(`${AGENT}/preview/${req.params.id}`);
    res.status(r.status).json(await r.json());
  } catch {
    res.status(500).json({ detail: "Agent service is not reachable" });
  }
});

app.delete("/api/datasets/:id", auth, owns, async (req, res) => {
  await Dataset.deleteOne({ datasetId: req.params.id, userId: req.userId });
  await Message.deleteMany({ datasetId: req.params.id, userId: req.userId });
  res.json({ ok: true });
});

app.get("/api/history/:id", auth, owns, async (req, res) => {
  res.json(await Message.find({ datasetId: req.params.id, userId: req.userId }).sort({ createdAt: 1 }));
});

// ---------- Ask ----------
app.post("/api/ask", auth, owns, async (req, res) => {
  try {
    const r = await fetch(`${AGENT}/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req.body),
    });
    const data = await r.json();
    if (!r.ok) return res.status(r.status).json(data);
    await Message.create({
      userId: req.userId, datasetId: req.body.dataset_id, question: req.body.question,
      answer: data.answer, code: data.code, attempts: data.attempts,
    });
    res.json(data);
  } catch {
    res.status(500).json({ detail: "Agent service is not reachable" });
  }
});

app.post("/api/ask/stream", auth, owns, async (req, res) => {
  try {
    const r = await fetch(`${AGENT}/ask/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req.body),
    });
    if (!r.ok) return res.status(r.status).json(await r.json());

    res.set({ "Content-Type": "text/event-stream", "Cache-Control": "no-cache", Connection: "keep-alive" });
    res.flushHeaders();

    const decoder = new TextDecoder();
    let buffer = "";
    for await (const chunk of r.body) {
      res.write(chunk);
      buffer += decoder.decode(chunk, { stream: true });
      let idx;
      while ((idx = buffer.indexOf("\n\n")) !== -1) {
        const raw = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        if (!raw.startsWith("data: ")) continue;
        const evt = JSON.parse(raw.slice(6));
        if (evt.type === "final") {
          await Message.create({
            userId: req.userId, datasetId: req.body.dataset_id, question: req.body.question,
            answer: evt.answer, code: evt.code, attempts: evt.attempts,
          });
        }
      }
    }
    res.end();
  } catch {
    if (!res.headersSent) res.status(500).json({ detail: "Agent service is not reachable" });
    else res.end();
  }
});

app.listen(process.env.PORT, () => console.log(`Express running on port ${process.env.PORT}`));