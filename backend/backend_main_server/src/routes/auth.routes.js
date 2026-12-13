import {
  registerController,
  loginController,
  logoutController,
  refreshController,
} from "../controller/auth.controller.js";
import authMiddleware from "../middleware/auth.middleware.js";

import express from "express";

const router = express.Router();

router.post("/register", registerController);
router.post("/login", loginController);
router.post("/logout", logoutController);
router.post("/refresh", refreshController);

router.get("/verify-token", authMiddleware, (req, res) => {
  res.status(200).json({ 
    success: true, 
    message: "Token is valid",
    user: req.user // optional: send back user info if your frontend needs it
  });
});

export default router;
