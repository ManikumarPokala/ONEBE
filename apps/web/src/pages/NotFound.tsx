import { LinkButton } from "../components/Button/LinkButton";
import { icons } from "../components/icons";

export function NotFound() {
  return (
    <main className="not-found">
      <div className="not-found__panel">
        <h1>Page not found</h1>
        <p>This address does not match any page in ONEBE. Check the link, or start again from home.</p>
        <LinkButton to="/" variant="primary" icon={icons.home}>
          Go to home
        </LinkButton>
      </div>
    </main>
  );
}
