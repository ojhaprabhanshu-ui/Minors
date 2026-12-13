import { authCookieOptions } from "../utils/token.js";
import jwt from "jsonwebtoken";
import UserModel from "../models/usermodel.js";
import { generateToken } from "../utils/token.js";

export const registerController = async (req, res) => {
  try {
    const { fullname, email, password, phone } = req.body;
    if (!fullname || !email || !password || !phone) {
      return res.status(400).json({
        success: false,
        message: "all the details are required",
      });
    }
    const newUser = await UserModel.create({
      fullname,
      email,
      password,
      phone,
    });

    const refreshToken = generateToken(newUser._id, "7d", newUser.tokenVersion || 0);
    const accessToken = generateToken(newUser._id, "30min", newUser.tokenVersion || 0);

    res.cookie("accessToken", accessToken, {
      ...authCookieOptions(30 * 60 * 1000),
    });
    res.cookie("refreshToken", refreshToken, {
      ...authCookieOptions(7 * 24 * 60 * 60 * 1000),
    });

    const userObj = newUser.toObject();
    delete userObj.password;

    res.status(201).json({
      success: true,
      message: "user created successfully",
      data: userObj,
    });
  } catch (error) {
    res.status(error.code === 11000 ? 409 : 500).json({
      success: false,
      message: error.code === 11000 ? "An account with this email already exists." : "internal server error during signup",
    });
  }
};

export const loginController = async (req, res) => {
  try {
    const { email, password } = req.body;
    if (!email || !password) {
      return res.status(400).json({
        success: false,
        message: "all the details are required",
      });
    }

    const isExisted = await UserModel.findOne({ email: email }).select("+password +tokenVersion");

    if (!isExisted) {
      return res.status(400).json({
        success: false,
        message: "user not found",
      });
    }
    const checkPass = await isExisted.comparePass(password);

    if (!checkPass) {
      return res.status(401).json({
        success: false,
        message: "invalid credentials",
      });
    }
    const refreshToken = generateToken(isExisted._id, "7d", isExisted.tokenVersion || 0);
    const accessToken = generateToken(isExisted._id, "30min", isExisted.tokenVersion || 0);

    res.cookie("accessToken", accessToken, {
      ...authCookieOptions(30 * 60 * 1000),
    });
    res.cookie("refreshToken", refreshToken, {
      ...authCookieOptions(7 * 24 * 60 * 60 * 1000),
    });

    const userObj = isExisted.toObject();
    delete userObj.password;
    return res.status(200).json({
      success: true,
      message: "loggedin successfully",
      data: userObj,
    });
  } catch (error) {
    res.status(500).json({
      success: false,
      message: "internal server error during login",
    });
  }
};


export const logoutController = async (req, res)=>{
  try {
    let userId = null;
    for (const token of [req.cookies?.accessToken, req.cookies?.refreshToken]) {
      if (!token || userId) continue;
      try { userId = jwt.verify(token, process.env.JWT_SECRET_KEY).id; } catch { /* Try the other cookie. */ }
    }
    if (userId) await UserModel.updateOne({ _id: userId }, { $inc: { tokenVersion: 1 } });
    res.clearCookie("accessToken", authCookieOptions(0));
    res.clearCookie("refreshToken", authCookieOptions(0));
    return res.status(200).json({ success: true, message: "logged out successfully" });
  } catch (error) {
     res.status(500).json({
      success: false,
      message: "internal server error during login",
      error: error.message || error,
    });
  }
}

export const refreshController = async (req, res) => {
  try {
    const token = req.cookies?.refreshToken;
    if (!token) return res.status(401).json({ success: false, message: "session expired" });
    const payload = jwt.verify(token, process.env.JWT_SECRET_KEY);
    const user = await UserModel.findById(payload.id).select("+tokenVersion");
    if (!user || (payload.tokenVersion || 0) !== (user.tokenVersion || 0)) {
      return res.status(401).json({ success: false, message: "session expired" });
    }
    res.cookie("accessToken", generateToken(user._id, "30min", user.tokenVersion || 0), authCookieOptions(30 * 60 * 1000));
    const userObj = user.toObject();
    delete userObj.password;
    delete userObj.tokenVersion;
    return res.json({ success: true, user: userObj });
  } catch {
    return res.status(401).json({ success: false, message: "session expired" });
  }
};
