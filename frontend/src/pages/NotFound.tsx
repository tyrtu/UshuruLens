import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-3 px-4 text-center">
      <img
        src="/assets/logo/ushurulens-logo-mark.png"
        alt=""
        aria-hidden="true"
        className="h-16 w-16 object-contain"
      />
      <h1 className="text-3xl font-bold text-slate-900">404</h1>
      <p className="text-sm text-slate-600">The page you were looking for does not exist.</p>
      <Link to="/" className="btn btn-primary mt-2">
        Back to dashboard
      </Link>
    </div>
  );
}
