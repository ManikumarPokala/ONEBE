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
    fetchMock.mockReset();
  });

  it("sends a signed-out visitor from home to sign-in", async () => {
    fetchMock.mockResolvedValue(unauthorized());
    renderAt("/");
    expect(await screen.findByRole("heading", { name: "Sign in to ONEBE" })).toBeInTheDocument();
  });

  it("signs in with the chosen role, shows home, then signs out with the CSRF token", async () => {
    const user = userEvent.setup();
    fetchMock
      .mockResolvedValueOnce(unauthorized()) // session check on /
      .mockResolvedValueOnce(json(200, { ...designer, roles: ["reviewer"] })) // dev-login
      .mockResolvedValueOnce(new Response(null, { status: 204 })); // logout
    renderAt("/");

    await user.selectOptions(await screen.findByLabelText("Role"), "reviewer");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("heading", { name: "Courses" })).toBeInTheDocument();
    expect(screen.getByText("Dev Designer")).toBeInTheDocument();
    expect(screen.getByText("Domain Reviewer")).toBeInTheDocument();
    const loginCall = fetchMock.mock.calls[1];
    expect(loginCall?.[0]).toBe("/api/v1/auth/dev-login");
    expect(loginCall?.[1]?.body).toBe(JSON.stringify({ role: "reviewer" }));

    // The top bar renders a labelled and an icon-only Sign out and CSS shows one of them; jsdom
    // loads no CSS, so both are present here. The first is the labelled one.
    await user.click(screen.getAllByRole("button", { name: "Sign out" })[0] as HTMLElement);
    expect(await screen.findByRole("heading", { name: "Sign in to ONEBE" })).toBeInTheDocument();
    const logoutCall = fetchMock.mock.calls[2];
    expect(logoutCall?.[0]).toBe("/api/v1/auth/logout");
    expect((logoutCall?.[1]?.headers as Record<string, string>)["X-CSRF-Token"]).toBe("test-token");
  });

  it("finishes signing out when the server has already lost the session", async () => {
    const user = userEvent.setup();
    fetchMock
      .mockResolvedValueOnce(json(200, designer)) // session check on /
      .mockResolvedValueOnce(unauthorized()); // logout: session unknown after an API restart
    renderAt("/");

    await user.click((await screen.findAllByRole("button", { name: "Sign out" }))[0] as HTMLElement);
    expect(await screen.findByRole("heading", { name: "Sign in to ONEBE" })).toBeInTheDocument();
  });

  it("shows an error, not a blank page, when the API is down", async () => {
    fetchMock.mockResolvedValue(json(503, { type: "about:blank", title: "Unavailable", status: 503 }));
    renderAt("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("The service is unavailable");
  });

  it("gives unknown pages a way back", async () => {
    renderAt("/no-such-page");
    expect(await screen.findByRole("link", { name: "Go to home" })).toHaveAttribute("href", "/");
  });
});
