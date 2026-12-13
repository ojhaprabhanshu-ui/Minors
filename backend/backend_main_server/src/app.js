import authroutes from "./routes/auth.routes.js"
import express from "express"
import cookieparser from "cookie-parser"
import dotenv from "dotenv"
dotenv.config()
import cors from "cors"


const app = express()

app.use(
  cors({
    origin: (process.env.FRONTEND_ORIGINS || "http://localhost:5173,http://localhost:5174").split(",").map((value) => value.trim()),
    credentials: true,
  })
);
app.use(express.json())
app.use(cookieparser())
app.use("/api/auth" , authroutes)


export default app;
