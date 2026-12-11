import { House } from "lucide-react";
import { Link } from "react-router";

export function NotFound() {
  return (
    <main className="not-found">
      <div className="not-found__panel">
        <h1>Page not found</h1>
        <p>This address does not match any page in ONEBE. Check the link, or start again from home.</p>
        <Link to="/" className="button button--primary">
          <House size={20} strokeWidth={2} aria-hidden="true" />
          Go to home
        </Link>
      </div>
    </main>
  );
}
