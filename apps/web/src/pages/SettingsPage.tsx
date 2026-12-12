import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useContext, useState, type SubmitEvent } from "react";
import { useNavigate } from "react-router";

import {
  api,
  type AuditLogEntry,
  type CourseCostRow,
  type GamePackSummary,
  type ModelApiStyle,
  type ModelInUse,
  type ModelSettings,
  type Role,
  type User,
  type UserRecord,
} from "../api";
import {
  Alert,
  Button,
  Checkbox,
  Dialog,
  EmptyState,
  KeyValueList,
  Meter,
  PageHeader,
  Panel,
  Select,
  Table,
  Tabs,
  TextField,
  icons,
} from "../components";
import type { TableColumn } from "../components/Table/Table";
import type { TabItem } from "../components/Tabs/Tabs";
import { ToastContext } from "../components/Toast/toastContext";
import { ROLE_LABELS, formatCount, formatDayTime, formatUsd, roleLabels } from "../screens/format";
import { S22AccessDenied } from "../screens/S22AccessDenied/S22AccessDenied";
import { extractProblemMessage } from "./errorHelpers";
import "./Phase6Pages.css";
import { ShellLayout } from "./ShellLayout";

export type SettingsTabId = "users" | "game-packs" | "models";

const TAB_ROUTES: Record<SettingsTabId, string> = {
  users: "/settings/users",
  "game-packs": "/settings/game-packs",
  models: "/settings/models",
};

const ALL_ROLES: readonly Role[] = ["designer", "reviewer", "admin", "viewer"];

const ROLE_HINTS: Record<Role, string> = {
  designer: "Create courses, edit lessons & assessments, produce media, and export archives.",
  reviewer: "Inspect QA reports and approve or request changes on courses.",
  admin: "Invite users, manage roles, toggle game packs, and configure model budgets.",
  viewer: "Read-only access to generated courses and learner preview.",
};

const AUDIT_ACTION_OPTIONS = [
  { value: "", label: "All actions" },
  { value: "user.invited", label: "user.invited" },
  { value: "user.updated", label: "user.updated" },
  { value: "auth.sign_in", label: "auth.sign_in" },
  { value: "auth.sign_in_refused", label: "auth.sign_in_refused" },
  { value: "auth.sign_out", label: "auth.sign_out" },
  { value: "game_pack.updated", label: "game_pack.updated" },
  { value: "settings.models_updated", label: "settings.models_updated" },
  { value: "course.submitted_for_review", label: "course.submitted_for_review" },
  { value: "course.review_approved", label: "course.review_approved" },
  { value: "course.review_changes_requested", label: "course.review_changes_requested" },
  { value: "course.review_rejected", label: "course.review_rejected" },
  { value: "export.completed", label: "export.completed" },
  { value: "export.failed", label: "export.failed" },
];

const MODEL_STYLE_OPTIONS: { value: ModelApiStyle; label: string }[] = [
  { value: "fake", label: "Deterministic test fake (local dev/test)" },
  { value: "openai", label: "Self-hosted OpenAI-compatible (vLLM / TGI)" },
  { value: "ollama", label: "Self-hosted Ollama server" },
];

interface InviteDialogProps {
  open: boolean;
  onClose: () => void;
  onInvited: () => void;
}

function InviteUserDialog({ open, onClose, onInvited }: InviteDialogProps) {
  const toast = useContext(ToastContext);
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [roles, setRoles] = useState<Role[]>(["designer"]);
  const [formError, setFormError] = useState<string | undefined>();

  const inviteMutation = useMutation({
    mutationFn: () =>
      api.inviteUser({
        email: email.trim(),
        display_name: displayName.trim(),
        roles,
      }),
    onSuccess: (created) => {
      toast?.show({ message: `Invited ${created.email}`, tone: "success" });
      onInvited();
      onClose();
    },
    onError: (err) => {
      setFormError(extractProblemMessage(err, "Couldn't invite user."));
    },
  });

  function toggleRole(role: Role, checked: boolean) {
    setRoles((prev) => (checked ? Array.from(new Set([...prev, role])) : prev.filter((r) => r !== role)));
  }

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!email.trim() || !email.includes("@")) {
      setFormError("Enter a valid email address.");
      return;
    }
    if (!displayName.trim()) {
      setFormError("Enter the user's display name.");
      return;
    }
    if (roles.length === 0) {
      setFormError("Select at least one role.");
      return;
    }
    setFormError(undefined);
    inviteMutation.mutate();
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      size="md"
      title="Invite a user"
      description="Add a team member to the Google sign-in allow-list and assign their initial roles."
      actions={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="invite-user-form"
            variant="primary"
            icon={icons.inviteUser}
            pending={inviteMutation.isPending}
            pendingLabel="Inviting"
          >
            Send invite
          </Button>
        </>
      }
    >
      <form id="invite-user-form" className="screen-stack" onSubmit={handleSubmit}>
        {formError && (
          <Alert tone="danger" announce title="Couldn't invite user">
            {formError}
          </Alert>
        )}
        <TextField
          id="invite-email"
          type="email"
          label="Email"
          placeholder="coach@team.example"
          value={email}
          onChange={(e) => {
            setEmail(e.target.value);
          }}
          required
        />
        <TextField
          id="invite-name"
          label="Display name"
          placeholder="Samira Verma"
          value={displayName}
          onChange={(e) => {
            setDisplayName(e.target.value);
          }}
          required
        />
        <fieldset className="p6-roles-group">
          <legend className="p6-roles-group__legend">Roles</legend>
          {ALL_ROLES.map((role) => (
            <Checkbox
              key={role}
              label={ROLE_LABELS[role]}
              hint={ROLE_HINTS[role]}
              checked={roles.includes(role)}
              onChange={(e) => {
                toggleRole(role, e.target.checked);
              }}
            />
          ))}
        </fieldset>
      </form>
    </Dialog>
  );
}

interface ManageUserDialogProps {
  target: UserRecord | null;
  onClose: () => void;
  onUpdated: () => void;
}

function ManageUserDialog({ target, onClose, onUpdated }: ManageUserDialogProps) {
  const toast = useContext(ToastContext);
  const [displayName, setDisplayName] = useState(target?.display_name ?? "");
  const [roles, setRoles] = useState<Role[]>(target?.roles ?? ["viewer"]);
  const [active, setActive] = useState(target?.active ?? true);
  const [formError, setFormError] = useState<string | undefined>();

  const updateMutation = useMutation({
    mutationFn: () => {
      if (!target) {
        return Promise.reject(new Error("No user selected"));
      }
      return api.updateUser(target.id, {
        display_name: displayName.trim(),
        roles,
        active,
      });
    },
    onSuccess: (updated) => {
      toast?.show({ message: `Updated ${updated.display_name}`, tone: "success" });
      onUpdated();
      onClose();
    },
    onError: (err) => {
      setFormError(extractProblemMessage(err, "Couldn't update user."));
    },
  });

  if (!target) return null;

  function toggleRole(role: Role, checked: boolean) {
    setRoles((prev) => (checked ? Array.from(new Set([...prev, role])) : prev.filter((r) => r !== role)));
  }

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!displayName.trim()) {
      setFormError("Display name cannot be blank.");
      return;
    }
    if (roles.length === 0) {
      setFormError("Keep at least one role assigned.");
      return;
    }
    setFormError(undefined);
    updateMutation.mutate();
  }

  return (
    <Dialog
      open
      onClose={onClose}
      size="md"
      title={`Manage ${target.display_name}`}
      description={target.email}
      actions={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="manage-user-form"
            variant="primary"
            pending={updateMutation.isPending}
            pendingLabel="Saving"
          >
            Save user
          </Button>
        </>
      }
    >
      <form id="manage-user-form" className="screen-stack" onSubmit={handleSubmit}>
        {formError && (
          <Alert tone="danger" announce title="Couldn't update user">
            {formError}
          </Alert>
        )}
        <TextField
          id="manage-display-name"
          label="Display name"
          value={displayName}
          onChange={(e) => {
            setDisplayName(e.target.value);
          }}
          required
        />
        <fieldset className="p6-roles-group">
          <legend className="p6-roles-group__legend">Roles</legend>
          {ALL_ROLES.map((role) => (
            <Checkbox
              key={role}
              label={ROLE_LABELS[role]}
              hint={ROLE_HINTS[role]}
              checked={roles.includes(role)}
              onChange={(e) => {
                toggleRole(role, e.target.checked);
              }}
            />
          ))}
        </fieldset>
        <Checkbox
          id="manage-user-active"
          label="Active account"
          hint="Deactivated users cannot sign in and active sessions are revoked."
          checked={active}
          onChange={(e) => {
            setActive(e.target.checked);
          }}
        />
      </form>
    </Dialog>
  );
}

interface ModelConfigFormProps {
  settings: ModelSettings;
  onSaved: () => void;
}

function ModelConfigForm({ settings, onSaved }: ModelConfigFormProps) {
  const toast = useContext(ToastContext);
  const [style, setStyle] = useState<ModelApiStyle>(settings.model_api_style);
  const [baseUrl, setBaseUrl] = useState(settings.model_base_url ?? "");
  const [modelId, setModelId] = useState(settings.model_id ?? "");
  const [monthlyBudget, setMonthlyBudget] = useState(String(settings.monthly_budget_usd));
  const [platformMonthly, setPlatformMonthly] = useState(String(settings.platform_monthly_usd));
  const [gpuRate, setGpuRate] = useState(String(settings.gpu_rate_usd_per_hour));
  const [formError, setFormError] = useState<string | undefined>();

  const saveMutation = useMutation({
    mutationFn: () =>
      api.updateModelSettings({
        model_api_style: style,
        model_base_url: baseUrl.trim() ? baseUrl.trim() : null,
        model_id: modelId.trim() ? modelId.trim() : null,
        monthly_budget_usd: Number(monthlyBudget),
        platform_monthly_usd: Number(platformMonthly),
        gpu_rate_usd_per_hour: Number(gpuRate),
      }),
    onSuccess: () => {
      setFormError(undefined);
      toast?.show({ message: "Model & budget settings saved", tone: "success" });
      onSaved();
    },
    onError: (err) => {
      setFormError(extractProblemMessage(err, "Couldn't save model settings."));
    },
  });

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const budgetNum = Number(monthlyBudget);
    const platformNum = Number(platformMonthly);
    const gpuNum = Number(gpuRate);
    if (!Number.isFinite(budgetNum) || budgetNum < 1) {
      setFormError("Monthly budget must be at least $1.00.");
      return;
    }
    if (!Number.isFinite(platformNum) || platformNum < 0) {
      setFormError("Platform fixed monthly cost cannot be negative.");
      return;
    }
    if (!Number.isFinite(gpuNum) || gpuNum < 0) {
      setFormError("GPU hourly rate cannot be negative.");
      return;
    }
    setFormError(undefined);
    saveMutation.mutate();
  }

  return (
    <form className="screen-stack" onSubmit={handleSubmit}>
      {formError && (
        <Alert tone="danger" announce title="Invalid model configuration">
          {formError}
        </Alert>
      )}
      <div className="p6-form-grid">
        <Select
          id="model-api-style"
          label="Model API style"
          options={MODEL_STYLE_OPTIONS}
          value={style}
          onChange={(e) => {
            setStyle(e.target.value as ModelApiStyle);
          }}
        />
        <TextField
          id="model-base-url"
          label="Self-hosted base URL"
          hint="Server root without /v1 (for example http://localhost:8001). Hosted paid vendor APIs are rejected."
          placeholder="http://localhost:8001"
          value={baseUrl}
          onChange={(e) => {
            setBaseUrl(e.target.value);
          }}
        />
        <TextField
          id="model-id"
          label="Model identifier"
          hint="Open-weight model name served by the endpoint."
          placeholder="Qwen/Qwen2.5-14B-Instruct"
          value={modelId}
          onChange={(e) => {
            setModelId(e.target.value);
          }}
        />
        <TextField
          id="monthly-budget"
          type="number"
          step="0.01"
          min="1"
          label="Monthly budget (USD)"
          value={monthlyBudget}
          onChange={(e) => {
            setMonthlyBudget(e.target.value);
          }}
        />
        <TextField
          id="platform-monthly"
          type="number"
          step="0.01"
          min="0"
          label="Platform baseline (USD / month)"
          value={platformMonthly}
          onChange={(e) => {
            setPlatformMonthly(e.target.value);
          }}
        />
        <TextField
          id="gpu-rate"
          type="number"
          step="0.01"
          min="0"
          label="GPU rate (USD / hour)"
          value={gpuRate}
          onChange={(e) => {
            setGpuRate(e.target.value);
          }}
        />
      </div>
      <div className="screen-actions">
        <Button
          type="submit"
          variant="primary"
          icon={icons.models}
          pending={saveMutation.isPending}
          pendingLabel="Saving"
        >
          Save model settings
        </Button>
      </div>
    </form>
  );
}

export function SettingsPage({ user, initialTab = "users" }: { user: User; initialTab?: SettingsTabId }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useContext(ToastContext);
  const isAdmin = user.roles.includes("admin");

  const [inviteOpen, setInviteOpen] = useState(false);
  const [manageTarget, setManageTarget] = useState<UserRecord | null>(null);
  const [auditAction, setAuditAction] = useState("");

  const usersQuery = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => api.listUsers(),
    enabled: isAdmin,
  });

  const auditQuery = useInfiniteQuery({
    queryKey: ["admin-audit-logs", auditAction],
    queryFn: ({ pageParam }) =>
      api.listAuditLogs({
        limit: 25,
        action: auditAction || undefined,
        cursor: pageParam,
      }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    enabled: isAdmin,
  });

  const packsQuery = useQuery({
    queryKey: ["admin-game-packs"],
    queryFn: api.listAllGamePacks,
    enabled: isAdmin,
  });

  const modelsQuery = useQuery({
    queryKey: ["admin-settings-models"],
    queryFn: () => api.getModelSettings(),
    enabled: isAdmin,
  });

  const costQuery = useQuery({
    queryKey: ["admin-settings-cost"],
    queryFn: () => api.getCostSummary(),
    enabled: isAdmin,
  });

  const togglePackMutation = useMutation({
    mutationFn: ({ packId, enabled }: { packId: string; enabled: boolean }) =>
      api.setGamePackEnabled(packId, enabled),
    onSuccess: (updated) => {
      toast?.show({
        message: `${updated.name} ${updated.enabled ? "enabled" : "disabled"}`,
        tone: "success",
      });
      void queryClient.invalidateQueries({ queryKey: ["admin-game-packs"] });
      void queryClient.invalidateQueries({ queryKey: ["game-packs"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-audit-logs"] });
    },
    onError: (err) => {
      toast?.show({ message: extractProblemMessage(err, "Couldn't update game pack."), tone: "danger" });
    },
  });

  if (!isAdmin) {
    return <S22AccessDenied page="Settings" roles={roleLabels(user.roles)} />;
  }

  const users = usersQuery.data ?? [];
  const auditEntries: AuditLogEntry[] = (auditQuery.data?.pages ?? []).flatMap((page) => page.items);
  const packs = packsQuery.data ?? [];
  const costSummary = costQuery.data;
  const modelSettings = modelsQuery.data;

  const invalidateUserAudit = () => {
    void queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-audit-logs"] });
  };

  const userColumns: TableColumn<UserRecord>[] = [
    {
      key: "person",
      header: "User",
      sortValue: (row) => row.display_name,
      cell: (row) => (
        <div className="p6-person">
          <span className="screen-strong">{row.display_name}</span>
          <span className="screen-muted screen-small">{row.email}</span>
        </div>
      ),
    },
    {
      key: "roles",
      header: "Roles",
      sortValue: (row) => row.roles.join(","),
      cell: (row) => roleLabels(row.roles).join(", "),
    },
    {
      key: "status",
      header: "Status",
      sortValue: (row) => (row.active ? "Active" : "Deactivated"),
      cell: (row) => (row.active ? "Active" : "Deactivated"),
    },
    {
      key: "google_bound",
      header: "Google account",
      cell: (row) => (row.google_bound ? "Linked" : "Not linked yet"),
    },
    {
      key: "last_login_at",
      header: "Last signed in",
      sortValue: (row) => row.last_login_at ?? "",
      cell: (row) => (row.last_login_at ? formatDayTime(row.last_login_at) : "Invited"),
    },
    {
      key: "actions",
      header: "Actions",
      cell: (row) => (
        <Button
          variant="secondary"
          onClick={() => {
            setManageTarget(row);
          }}
        >
          Manage
        </Button>
      ),
    },
  ];

  const auditColumns: TableColumn<AuditLogEntry>[] = [
    {
      key: "created_at",
      header: "Time",
      sortValue: (row) => row.created_at,
      cell: (row) => formatDayTime(row.created_at),
    },
    {
      key: "action",
      header: "Action",
      sortValue: (row) => row.action,
      cell: (row) => <code>{row.action}</code>,
    },
    {
      key: "actor",
      header: "Actor",
      sortValue: (row) => row.actor_email ?? row.actor_id ?? "",
      cell: (row) => row.actor_email ?? row.actor_id ?? "System",
    },
    {
      key: "target",
      header: "Target",
      cell: (row) =>
        row.target_id ? `${row.target_kind}: ${row.target_id}` : row.target_kind,
    },
  ];

  const packColumns: TableColumn<GamePackSummary>[] = [
    {
      key: "name",
      header: "Game pack",
      sortValue: (row) => row.name,
      cell: (row) => (
        <div className="p6-person">
          <span className="screen-strong">{row.name}</span>
          <code className="screen-small screen-muted">{row.id}</code>
        </div>
      ),
    },
    {
      key: "patch",
      header: "Patch",
      sortValue: (row) => row.patch_version,
      cell: (row) => <span className="screen-numeric">{row.patch_version}</span>,
    },
    {
      key: "courses",
      header: "Courses",
      numeric: true,
      sortValue: (row) => costSummary?.courses_per_pack[row.id] ?? 0,
      cell: (row) => (
        <span className="screen-numeric">
          {formatCount(costSummary?.courses_per_pack[row.id] ?? 0)}
        </span>
      ),
    },
    {
      key: "enabled",
      header: "Availability",
      sortValue: (row) => (row.enabled ? "Enabled" : "Disabled"),
      cell: (row) => (row.enabled ? "Enabled" : "Disabled"),
    },
    {
      key: "actions",
      header: "Action",
      cell: (row) => (
        <Button
          variant={row.enabled ? "secondary" : "primary"}
          pending={togglePackMutation.isPending && togglePackMutation.variables.packId === row.id}
          pendingLabel={row.enabled ? "Disabling" : "Enabling"}
          onClick={() => {
            togglePackMutation.mutate({ packId: row.id, enabled: !row.enabled });
          }}
        >
          {row.enabled ? "Disable" : "Enable"}
        </Button>
      ),
    },
  ];

  const costColumns: TableColumn<CourseCostRow>[] = [
    {
      key: "course",
      header: "Course",
      sortValue: (row) => row.course,
      cell: (row) => row.course,
    },
    {
      key: "runs",
      header: "Runs",
      numeric: true,
      sortValue: (row) => row.runs,
      cell: (row) => <span className="screen-numeric">{formatCount(row.runs)}</span>,
    },
    {
      key: "gpu",
      header: "GPU s",
      numeric: true,
      sortValue: (row) => row.gpu_seconds,
      cell: (row) => <span className="screen-numeric">{row.gpu_seconds.toFixed(1)}</span>,
    },
    {
      key: "tokens",
      header: "Tokens (in / out)",
      numeric: true,
      sortValue: (row) => row.tokens_in + row.tokens_out,
      cell: (row) => (
        <span className="screen-numeric">
          {formatCount(row.tokens_in)} / {formatCount(row.tokens_out)}
        </span>
      ),
    },
    {
      key: "cost",
      header: "Est. cost",
      numeric: true,
      sortValue: (row) => row.est_cost_usd,
      cell: (row) => <span className="screen-numeric">{formatUsd(row.est_cost_usd)}</span>,
    },
  ];

  const modelStackColumns: TableColumn<ModelInUse>[] = [
    { key: "role", header: "Stage", cell: (row) => row.role },
    { key: "name", header: "Provider", cell: (row) => row.name },
    { key: "model_id", header: "Model ID", cell: (row) => <code>{row.model_id}</code> },
    { key: "licence", header: "Licence", cell: (row) => row.licence },
  ];

  const tabs: TabItem[] = [
    {
      id: "users",
      label: "Users & audit log",
      icon: icons.users,
      content: (
        <div className="screen-stack screen-stack--loose">
          <Panel
            title="Invited users"
            description="Manage the Google sign-in allow-list, user roles, and active status."
            tone="flush"
            actions={
              <Button
                variant="primary"
                icon={icons.inviteUser}
                onClick={() => {
                  setInviteOpen(true);
                }}
              >
                Invite user
              </Button>
            }
          >
            <Table
              caption="Invited platform users"
              captionHidden
              columns={userColumns}
              rows={users}
              rowKey={(row) => row.id}
              state={usersQuery.isError ? "error" : usersQuery.isPending ? "loading" : "ready"}
              errorMessage={usersQuery.isError ? extractProblemMessage(usersQuery.error) : undefined}
              onRetry={() => {
                void usersQuery.refetch();
              }}
              empty={
                <EmptyState
                  headingLevel={3}
                  title="No users invited yet"
                  description="Invite the first team member to grant access."
                />
              }
            />
          </Panel>

          <Panel
            title="Security audit log"
            description="Append-only record of sign-ins, role updates, game pack toggles, reviews, and exports."
            tone="flush"
            actions={
              <div className="p6-toolbar">
                <Select
                  id="audit-action-filter"
                  label="Filter by action"
                  options={AUDIT_ACTION_OPTIONS}
                  value={auditAction}
                  onChange={(e) => {
                    setAuditAction(e.target.value);
                  }}
                />
                <Button
                  variant="secondary"
                  icon={icons.regenerate}
                  pending={auditQuery.isFetching && !auditQuery.isFetchingNextPage}
                  onClick={() => {
                    void auditQuery.refetch();
                  }}
                >
                  Refresh
                </Button>
              </div>
            }
          >
            <Table
              caption="Security audit log entries"
              captionHidden
              columns={auditColumns}
              rows={auditEntries}
              rowKey={(row) => row.id}
              state={auditQuery.isError ? "error" : auditQuery.isPending ? "loading" : "ready"}
              errorMessage={auditQuery.isError ? extractProblemMessage(auditQuery.error) : undefined}
              onRetry={() => {
                void auditQuery.refetch();
              }}
              empty={
                <EmptyState
                  headingLevel={3}
                  title="No audit events match"
                  description="Clear the action filter or check back after platform activity."
                />
              }
            />
            {auditQuery.hasNextPage && (
              <div className="screen-actions">
                <Button
                  variant="secondary"
                  pending={auditQuery.isFetchingNextPage}
                  pendingLabel="Loading more"
                  onClick={() => {
                    void auditQuery.fetchNextPage();
                  }}
                >
                  Load more events
                </Button>
              </div>
            )}
          </Panel>
        </div>
      ),
    },
    {
      id: "game-packs",
      label: "Game packs",
      icon: icons.gamePack,
      content: (
        <Panel
          title="Game pack availability"
          description="Enable or disable packs shown in the New Course wizard. Existing courses keep their pinned patch."
          tone="flush"
        >
          <Table
            caption="Registered game packs"
            captionHidden
            columns={packColumns}
            rows={packs}
            rowKey={(row) => row.id}
            state={packsQuery.isError ? "error" : packsQuery.isPending ? "loading" : "ready"}
            errorMessage={packsQuery.isError ? extractProblemMessage(packsQuery.error) : undefined}
            onRetry={() => {
              void packsQuery.refetch();
            }}
            empty={
              <EmptyState
                headingLevel={3}
                title="No game packs found"
                description="Register a game pack manifest under game_packs/ to see it here."
              />
            }
          />
        </Panel>
      ),
    },
    {
      id: "models",
      label: "Models & cost",
      icon: icons.models,
      content: (
        <div className="screen-stack screen-stack--loose">
          <Panel
            title="Monthly spend & budget"
            description="Self-hosted inference estimates combined with fixed platform baseline cost."
          >
            {costQuery.isError && (
              <Alert
                tone="danger"
                title="Couldn't load cost telemetry"
                action={
                  <Button
                    variant="secondary"
                    onClick={() => {
                      void costQuery.refetch();
                    }}
                  >
                    Try again
                  </Button>
                }
              >
                {extractProblemMessage(costQuery.error)}
              </Alert>
            )}
            {costSummary && (
              <div className="p6-budget">
                <Meter
                  label={`Spend in ${costSummary.month}`}
                  value={costSummary.total_usd}
                  max={costSummary.budget_usd}
                  valueText={`${formatUsd(costSummary.total_usd)} of ${formatUsd(costSummary.budget_usd)} budget`}
                />
                <KeyValueList
                  items={[
                    {
                      id: "course_runs",
                      term: "Course generation runs",
                      value: formatUsd(costSummary.course_total_usd),
                      numeric: true,
                    },
                    {
                      id: "platform",
                      term: "Platform baseline",
                      value: formatUsd(costSummary.platform_usd),
                      numeric: true,
                    },
                    {
                      id: "total",
                      term: "Total estimated spend",
                      value: formatUsd(costSummary.total_usd),
                      numeric: true,
                    },
                  ]}
                />
              </div>
            )}
          </Panel>

          <Panel
            title="Cost by course"
            description="Aggregated token and GPU estimates across generation runs this month."
            tone="flush"
          >
            <Table
              caption="Course generation cost telemetry"
              captionHidden
              columns={costColumns}
              rows={costSummary?.rows ?? []}
              rowKey={(row) => row.course_id}
              state={costQuery.isError ? "error" : costQuery.isPending ? "loading" : "ready"}
              errorMessage={costQuery.isError ? extractProblemMessage(costQuery.error) : undefined}
              onRetry={() => {
                void costQuery.refetch();
              }}
              empty={
                <EmptyState
                  headingLevel={3}
                  title="No generation runs this month"
                  description="Course cost rows appear here once generation runs record telemetry."
                />
              }
            />
          </Panel>

          <Panel
            title="Self-hosted model endpoint & budget"
            description="Configure open-weight model endpoints. External paid vendor AI APIs are blocked."
          >
            <Alert tone="info" title="Runtime model routing">
              Budget and GPU rate changes apply immediately to cost reports. Model API style, base URL, and model ID
              are saved and audited here, and take effect in live API and worker processes after updating
              ONEBE_MODEL_* environment variables and restarting the services.
            </Alert>
            {modelsQuery.isError && (
              <Alert
                tone="danger"
                title="Couldn't load model settings"
                action={
                  <Button
                    variant="secondary"
                    onClick={() => {
                      void modelsQuery.refetch();
                    }}
                  >
                    Try again
                  </Button>
                }
              >
                {extractProblemMessage(modelsQuery.error)}
              </Alert>
            )}
            {modelSettings && (
              <ModelConfigForm
                key={`${modelSettings.model_api_style}|${modelSettings.model_base_url ?? ""}|${modelSettings.model_id ?? ""}|${String(modelSettings.monthly_budget_usd)}|${String(modelSettings.platform_monthly_usd)}|${String(modelSettings.gpu_rate_usd_per_hour)}`}
                settings={modelSettings}
                onSaved={() => {
                  void queryClient.invalidateQueries({ queryKey: ["admin-settings-models"] });
                  void queryClient.invalidateQueries({ queryKey: ["admin-settings-cost"] });
                  void queryClient.invalidateQueries({ queryKey: ["admin-audit-logs"] });
                }}
              />
            )}
          </Panel>

          <Panel title="Active model stack" description="Open-weight and self-hosted components currently wired." tone="flush">
            <Table
              caption="Active model components"
              captionHidden
              columns={modelStackColumns}
              rows={modelSettings?.models_in_use ?? []}
              rowKey={(row) => row.role}
              state={modelsQuery.isError ? "error" : modelsQuery.isPending ? "loading" : "ready"}
              empty={
                <EmptyState
                  headingLevel={3}
                  title="No models reported"
                  description="Save a model configuration above to populate the active stack."
                />
              }
            />
          </Panel>
        </div>
      ),
    },
  ];

  return (
    <ShellLayout user={user}>
      <div className="screen p6-screen">
        <PageHeader
          title="Settings"
          meta="Platform administration: team access, security audit log, game packs, and self-hosted models."
        />
        <Tabs
          label="Settings sections"
          tabs={tabs}
          selectedId={initialTab}
          onSelectedChange={(id) => {
            const nextRoute = TAB_ROUTES[id as SettingsTabId];
            if (nextRoute) {
              void navigate(nextRoute);
            }
          }}
        />
      </div>

      <InviteUserDialog
        key={inviteOpen ? "invite-open" : "invite-closed"}
        open={inviteOpen}
        onClose={() => {
          setInviteOpen(false);
        }}
        onInvited={invalidateUserAudit}
      />
      <ManageUserDialog
        key={manageTarget ? `${manageTarget.id}-${String(manageTarget.active)}-${manageTarget.roles.join(",")}` : "none"}
        target={manageTarget}
        onClose={() => {
          setManageTarget(null);
        }}
        onUpdated={invalidateUserAudit}
      />
    </ShellLayout>
  );
}
