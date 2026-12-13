import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "./auth";

export default function ProtectedRoute() {
  const { user, loading } = useAuth();

  // Show a loading spinner or blank screen while verifying
  if (loading) {
    return (
      <div className="container py-5 text-center">
        <div className="spinner-border text-primary me-2"></div> Checking authentication...
      </div>
    );
  }

  // If not authenticated, redirect to login
  if (!user) {
    return <Navigate to="/login" replace />;
  }

  // If authenticated, render the child route component
  return <Outlet />;
}
