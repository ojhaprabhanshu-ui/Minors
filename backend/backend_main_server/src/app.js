import authroutes from "./routes/auth.routes.js"
import express from "express"
import cookieparser from "cookie-parser"
import dotenv from "dotenv"
dotenv.config()
import cors from "cors"


const app = express()

const normalizeOrigin = (value = "") => value.trim().replace(/\/+$/, "").toLowerCase();
const allowedOrigins = new Set([
  ...((process.env.FRONTEND_ORIGINS || "").split(",").map(normalizeOrigin)),
  "http://localhost:5173",
  "http://localhost:5174",
  "https://vireza-gamma.vercel.app",
].filter(Boolean));

app.use(
  cors({
    origin: (origin, callback) => {
      // Requests without an Origin header are server-to-server or health checks.
      if (!origin || allowedOrigins.has(normalizeOrigin(origin))) return callback(null, true);
      return callback(null, false);
    },
    credentials: true,
  })
);
app.use(express.json())
app.use(cookieparser())

app.get("/", (_req, res) => {
  res.status(200).json({ status: "success", message: "Vireza authentication API is running" });
});

app.use("/api/auth" , authroutes)


export default app;
