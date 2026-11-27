import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <div className="card card-pad flex flex-col items-center gap-2 py-12 text-center">
      <img
        src="/assets/logo/ushurulens-logo-mark.png"
        alt=""
        aria-hidden="true"
        className="h-14 w-14 object-contain"
      />
      <p className="eyebrow">Page not found</p>
      <h1 className="text-3xl font-bold text-slate-900">404</h1>
      <p className="text-sm text-slate-600">
        The page you were looking for does not exist or may have been moved.
      </p>
      <Link to="/" className="btn btn-primary mt-2">
        Back to dashboard
      </Link>
    </div>
  );
}
