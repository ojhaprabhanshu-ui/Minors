import { useContext } from "react";
import { AuthContext } from "./AuthContext";

export const useAuth = () => useContext(AuthContext);
export const notifyAuthChange = () => window.dispatchEvent(new Event("vireza-auth-change"));
