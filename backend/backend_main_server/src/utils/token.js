import dotenv from "dotenv";
dotenv.config();
import jwt from "jsonwebtoken";

export const generateToken = (id, time, tokenVersion = 0) => {
  if (!process.env.JWT_SECRET_KEY) throw new Error("JWT_SECRET_KEY is not configured");
  return jwt.sign({ id, tokenVersion }, process.env.JWT_SECRET_KEY, {
    expiresIn: time,
  });
};

export const authCookieOptions = (maxAge) => ({
  httpOnly: true,
  secure: process.env.NODE_ENV === "production",
  sameSite: process.env.COOKIE_SAME_SITE || (process.env.NODE_ENV === "production" ? "none" : "lax"),
  path: "/",
  maxAge,
});
