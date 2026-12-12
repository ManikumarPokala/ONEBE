import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import type { User } from "./api";

const designer: User = {
  id: "usr_01JF0000000000000000000002",
  email: "dev-designer@onebe.local",
  display_name: "Dev Designer",
  roles: ["designer"],
};

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": status >= 400 ? "application/problem+json" : "application/json" },
  });
}

const unauthorized = () => json(401, { type: "about:blank", title: "Unauthorized", status: 401 });

function renderAt(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("ONEBE skeleton journey", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
    document.cookie = "onebe_csrf=test-token";
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
    fetchMock.mockReset();
  });

  it("sends a signed-out visitor from home to sign-in", async () => {
    fetchMock.mockResolvedValue(unauthorized());
    renderAt("/");
    expect(await screen.findByRole("heading", { name: "Sign in to ONEBE" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sign in with Google" })).toHaveAttribute(
      "href",
      "/api/v1/auth/google/start",
    );
  });

  it("shows OAuth error alert and hides dev login when VITE_AUTH_MODE=google", async () => {
    vi.stubEnv("VITE_AUTH_MODE", "google");
    fetchMock.mockResolvedValue(unauthorized());
    renderAt("/sign-in?error=oauth_denied");
    expect(await screen.findByRole("heading", { name: "Sign in to ONEBE" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sign in with Google" })).toHaveAttribute(
      "href",
      "/api/v1/auth/google/start",
    );
    expect(screen.getByText("Sign-in didn't finish")).toBeInTheDocument();
    expect(screen.queryByLabelText("Role")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sign in" })).not.toBeInTheDocument();
  });

  it("signs in with the chosen role, shows home, then signs out with the CSRF token", async () => {
    const user = userEvent.setup();
    let loggedIn = false;
    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") {
        return Promise.resolve(loggedIn ? json(200, { ...designer, roles: ["reviewer"] }) : unauthorized());
      }
      if (url === "/api/v1/auth/dev-login") {
        loggedIn = true;
        return Promise.resolve(json(200, { ...designer, roles: ["reviewer"] }));
      }
      if (url === "/api/v1/auth/logout") {
        loggedIn = false;
        return Promise.resolve(new Response(null, { status: 204 }));
      }
      if (url === "/api/v1/courses") {
        return Promise.resolve(json(200, { items: [], next_cursor: null }));
      }
      if (url === "/api/v1/game-packs") {
        return Promise.resolve(json(200, []));
      }
      return Promise.resolve(json(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });
    renderAt("/");

    await user.selectOptions(await screen.findByLabelText("Role"), "reviewer");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("heading", { name: "Courses" })).toBeInTheDocument();
    expect(screen.getByText("Dev Designer")).toBeInTheDocument();
    expect(screen.getByText("Domain Reviewer")).toBeInTheDocument();
    const loginCall = fetchMock.mock.calls.find(([url]) => url === "/api/v1/auth/dev-login");
    expect(loginCall?.[1]?.body).toBe(JSON.stringify({ role: "reviewer" }));

    // The top bar renders a labelled and an icon-only Sign out and CSS shows one of them; jsdom
    // loads no CSS, so both are present here. The first is the labelled one.
    await user.click(screen.getAllByRole("button", { name: "Sign out" })[0] as HTMLElement);
    expect(await screen.findByRole("heading", { name: "Sign in to ONEBE" })).toBeInTheDocument();
    const logoutCall = fetchMock.mock.calls.find(([url]) => url === "/api/v1/auth/logout");
    expect((logoutCall?.[1]?.headers as Record<string, string>)["X-CSRF-Token"]).toBe("test-token");
  });

  it("finishes signing out when the server has already lost the session", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, designer));
      if (url === "/api/v1/auth/logout") return Promise.resolve(unauthorized());
      if (url === "/api/v1/courses") return Promise.resolve(json(200, { items: [], next_cursor: null }));
      if (url === "/api/v1/game-packs") return Promise.resolve(json(200, []));
      return Promise.resolve(json(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });
    renderAt("/");

    await user.click((await screen.findAllByRole("button", { name: "Sign out" }))[0] as HTMLElement);
    expect(await screen.findByRole("heading", { name: "Sign in to ONEBE" })).toBeInTheDocument();
  });

  it("shows an error, not a blank page, when the API is down", async () => {
    fetchMock.mockResolvedValue(json(503, { type: "about:blank", title: "Unavailable", status: 503 }));
    renderAt("/");
    expect(await screen.findByRole("heading", { name: "ONEBE didn't load" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("gives unknown pages a way back", async () => {
    fetchMock.mockResolvedValue(unauthorized());
    renderAt("/this-route-does-not-exist");
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to home" })).toHaveAttribute("href", "/");
  });

  it("renders the course wizard for designers and blocks non-designers cleanly", async () => {
    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") {
        return Promise.resolve(json(200, { ...designer, roles: ["viewer"] }));
      }
      return Promise.resolve(json(200, []));
    });
    renderAt("/courses/new");
    expect(await screen.findByRole("heading", { name: "Your role can't open this page" })).toBeInTheDocument();

    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, designer));
      if (url === "/api/v1/game-packs") {
        return Promise.resolve(json(200, [{ id: "bgmi", name: "BGMI", patch_version: "4.7.0", enabled: true }]));
      }
      return Promise.resolve(json(200, []));
    });
    renderAt("/courses/new");
    expect(await screen.findByRole("heading", { name: "New course" })).toBeInTheDocument();
    expect(await screen.findByText(/BGMI/)).toBeInTheDocument();
  });
});
