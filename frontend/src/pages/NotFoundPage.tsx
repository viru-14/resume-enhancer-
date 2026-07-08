import { Link } from "react-router";

export function NotFoundPage() {
  return (
    <div className="auth-page">
      <div className="auth-card">
        <h1>Page not found</h1>
        <p className="auth-subtitle">The page you are looking for does not exist.</p>
        <Link className="btn btn-primary btn-block" to="/dashboard">
          Back to the app
        </Link>
      </div>
    </div>
  );
}
