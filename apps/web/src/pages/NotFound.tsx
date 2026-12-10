import { Link } from "react-router";

export function NotFound() {
  return (
    <main className="sign-in">
      <h1>Page not found</h1>
      <p>
        <Link to="/">Go to home</Link>
      </p>
    </main>
  );
}
