import UserModel from "../models/usermodel.js";
import jwt from "jsonwebtoken"
import dotenv from "dotenv"
dotenv.config()

const authMiddleware= async(req, res , next)=>{
  try {
      const token = req.cookies.accessToken

      if(!token){
            return res.status(401).json({
          success: false,
          message: "token not found",
        });
      }

      let decode= jwt.verify(token , process.env.JWT_SECRET_KEY)
       if (!decode) {
        return res.status(401).json({
          success: false,
          message: "invalid token",
        });
      }
      const user  = await UserModel.findById(decode.id).select("-password +tokenVersion")
      if (!user || (decode.tokenVersion || 0) !== (user.tokenVersion || 0)) {
        return res.status(401).json({ success: false, message: "session expired" });
      }

      const userData = user.toObject();
      delete userData.tokenVersion;
      req.user = userData;
      next()
  } catch (error) {
      return res.status(error.name === "JsonWebTokenError" || error.name === "TokenExpiredError" ? 401 : 500).json({
          success: false,
          message: "internal server error in middleware",
          error : error.message || error
            });
  }
}

export default authMiddleware
