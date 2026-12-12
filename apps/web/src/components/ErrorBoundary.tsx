import { Component, type ReactNode } from "react";
import { useLocation } from "react-router";

import { S20FullPage } from "../screens/S20ErrorRecovery/S20ErrorRecovery";

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  reference?: string;
}

/** Top-level UI error boundary rendering the branded S20 full-page recovery screen. */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  override state: ErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): ErrorBoundaryState {
    const reference = `ERR-${Date.now().toString(36).toUpperCase()}`;
    return { hasError: true, reference };
  }

  override componentDidCatch(): void {
    // Error details stay out of the UI; S20 shows a safe opaque reference code.
  }

  private handleRetry = (): void => {
    this.setState({ hasError: false, reference: undefined });
  };

  override render(): ReactNode {
    if (this.state.hasError) {
      return <S20FullPage reference={this.state.reference} onRetry={this.handleRetry} />;
    }
    return this.props.children;
  }
}

/** Resets ErrorBoundary state automatically when navigating (for example clicking "Go to home"). */
export function RouteErrorBoundary({ children }: ErrorBoundaryProps) {
  const { pathname } = useLocation();
  return <ErrorBoundary key={pathname}>{children}</ErrorBoundary>;
}
