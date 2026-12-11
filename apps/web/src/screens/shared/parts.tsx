import type { ReactNode } from "react";

import { Alert, Button, icons, LinkButton } from "../../components";

/** "You're viewing this course read-only" (UI_UX_GUIDELINES §6): a banner, not disabled fields. */
export function ReadOnlyBanner({ children }: { children?: ReactNode }) {
  return (
    <Alert tone="info" title="You're viewing this course read-only">
      {children ?? "Only Course Designers can change it. You can read every section and preview the course."}
    </Alert>
  );
}

export interface LoadErrorProps {
  /** What failed, for example "We couldn't load this course." */
  title: string;
  /** How to recover, in plain words. */
  children?: ReactNode;
  onRetry?: () => void;
  /** The parent screen: there is always a way out (S20). */
  parent?: { to: string; label: string };
}

/** S20 in place: the region that failed says so, with Try again and a link to its parent. */
export function LoadError({ title, children, onRetry, parent }: LoadErrorProps) {
  return (
    <Alert
      tone="danger"
      title={title}
      action={
        <span className="screen-actions">
          <Button variant="secondary" icon={icons.regenerate} onClick={onRetry}>
            Try again
          </Button>
          {parent && (
            <LinkButton to={parent.to} variant="quiet">
              {parent.label}
            </LinkButton>
          )}
        </span>
      }
    >
      {children ?? "Check your connection, then try again. Nothing you entered is lost."}
    </Alert>
  );
}

/** A loading region: announced once, drawn as a skeleton of the final layout (§5). */
export function Loading({ label, children, className }: { label: string; children: ReactNode; className?: string }) {
  return (
    <div role="status" aria-label={label} className={className ?? "screen-stack"}>
      {children}
    </div>
  );
}

/**
 * Lesson and assessment text (`longText`, CommonMark) as the screens show it: headings, lists and
 * paragraphs. The real renderer (sanitised CommonMark) arrives with the editors in Phase 4.
 */
export function Prose({ text, headingLevel = 3 }: { text: string; headingLevel?: 3 | 4 }) {
  const blocks = text.split(/\n{2,}/);
  const Heading = headingLevel === 3 ? "h3" : "h4";
  return (
    <div className="screen-prose">
      {blocks.map((block, index) => {
        const key = `${String(index)}-${block.slice(0, 12)}`;
        if (block.startsWith("## ")) return <Heading key={key}>{block.slice(3)}</Heading>;
        if (block.startsWith("- ")) {
          return (
            <ul key={key}>
              {block.split("\n").map((line) => (
                <li key={line}>{line.replace(/^- /, "")}</li>
              ))}
            </ul>
          );
        }
        return <p key={key}>{block}</p>;
      })}
    </div>
  );
}
