import { useId, type ReactNode } from "react";

import {
  Button,
  Checkbox,
  Dialog,
  EmptyState,
  Icon,
  IconButton,
  icons,
  Meter,
  PageHeader,
  Panel,
  Select,
  Skeleton,
  Table,
  Tabs,
  TextField,
  type TableColumn,
} from "../../components";
import type { AuditEvent, TeamMember } from "../fixtures";
import { formatAgo, formatCount, formatDayTime, formatUsd, ROLE_LABELS } from "../format";
import type { GamePackSummary, LoadState, Role } from "../types";
import "../../components/internal/utilities.css";
import "../screens.css";
import "./S16Settings.css";

export type SettingsTab = "users" | "game-packs" | "models";

export interface InviteForm {
  email: string;
  roles: readonly Role[];
  errors?: { email?: string; roles?: string };
  sending?: boolean;
}

export interface CostRow {
  course: string;
  runs: number;
  gpu_seconds: number;
  cost: number;
}

export interface ModelInUse {
  role: string;
  name: string;
  model_id: string;
  licence: string;
}

export interface S16SettingsProps {
  tab: SettingsTab;
  /** Load state of the open tab. */
  state: LoadState;
  now: string;
  /* Users and audit log (S16; the management API is planned for Phase 3). */
  team?: readonly TeamMember[];
  audit?: readonly AuditEvent[];
  /** The invite dialog, open when set. */
  invite?: InviteForm;
  /* Game packs (S17; `listGamePacks`, management planned). */
  packs?: readonly GamePackSummary[];
  coursesPerPack?: Readonly<Record<string, number>>;
  /* Models and cost (S18). */
  cost?: { month: string; budget_usd: number; rows: readonly CostRow[]; platform_usd: number };
  models?: readonly ModelInUse[];
  onTabChange?: (tab: SettingsTab) => void;
  onInvite?: () => void;
  onInviteChange?: (form: InviteForm) => void;
  onInviteSend?: () => void;
  onInviteCancel?: () => void;
  onTogglePack?: (id: string, enable: boolean) => void;
  onRetry?: () => void;
}

const ROLES: readonly Role[] = ["designer", "reviewer", "admin", "viewer"];
const ROLE_HINTS: Record<Role, string> = {
  designer: "Creates courses, edits content and starts exports",
  reviewer: "Approves courses, requests changes or rejects",
  admin: "Manages people, game packs and cost",
  viewer: "Reads and previews courses",
};

/**
 * S16, S17 and S18 Settings (WIREFRAMES §4), for Admins: one page with three tabs, Users (with the
 * audit log), Game packs, and Models and cost.
 */
export function S16Settings(props: S16SettingsProps) {
  const { tab, onTabChange } = props;
  return (
    <div className="screen">
      <PageHeader title="Settings" meta="People, game packs, models and cost for your team." />
      <Tabs
        label="Settings sections"
        selectedId={tab}
        onSelectedChange={(id) => onTabChange?.(id as SettingsTab)}
        tabs={[
          { id: "users", label: "Users", icon: icons.users, content: <UsersTab {...props} /> },
          { id: "game-packs", label: "Game packs", icon: icons.gamePack, content: <PacksTab {...props} /> },
          { id: "models", label: "Models and cost", icon: icons.cost, content: <CostTab {...props} /> },
        ]}
      />
    </div>
  );
}

function UsersTab({ state, now, team = [], audit = [], invite, onInvite, onInviteChange, onInviteSend, onInviteCancel, onRetry }: S16SettingsProps) {
  const rolesErrorId = useId();
  const columns: TableColumn<TeamMember>[] = [
    {
      key: "name",
      header: "Name and email",
      sortValue: (m) => m.user.display_name,
      cell: (m) => (
        <span className="settings-person">
          <span className="screen-strong">{m.user.display_name}</span>
          <span className="screen-small screen-muted">{m.user.email}</span>
        </span>
      ),
    },
    {
      key: "roles",
      header: "Roles",
      cell: (m) => (
        <span className="screen-chips">
          {m.user.roles.map((role) => (
            <span key={role} className="screen-chip">
              {ROLE_LABELS[role]}
            </span>
          ))}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      sortValue: (m) => m.status,
      cell: (m) =>
        m.status === "active" ? (
          <span className="screen-small">Active</span>
        ) : (
          <span className="settings-invited">
            <Icon icon={icons.inviteUser} size="sm" />
            Invited
          </span>
        ),
    },
    {
      key: "last",
      header: "Last active",
      sortValue: (m) => m.last_active ?? "",
      cell: (m) => <span className="screen-small screen-muted">{m.last_active ? formatAgo(m.last_active, now) : "Not signed in yet"}</span>,
    },
    {
      key: "manage",
      header: "Manage",
      width: "var(--onebe-space-80)",
      cell: (m) => <IconButton icon={icons.more} label={`Change roles or remove ${m.user.display_name}`} tooltipPlacement="bottom" />,
    },
  ];
  const auditColumns: TableColumn<AuditEvent>[] = [
    { key: "at", header: "When", sortValue: (e) => e.at, cell: (e) => <span className="screen-small screen-numeric">{formatDayTime(e.at)}</span> },
    { key: "actor", header: "Who", sortValue: (e) => e.actor, cell: (e) => e.actor },
    { key: "action", header: "Action", cell: (e) => e.action },
    { key: "target", header: "Target", cell: (e) => <span className="screen-small">{e.target}</span> },
  ];
  const people = Array.from(new Set(audit.map((e) => e.actor)));
  const actions = Array.from(new Set(audit.map((e) => e.action)));

  return (
    <div className="screen-stack screen-stack--loose settings-tab">
      <TableSection
        title="Users"
        description="Only people invited here can sign in. Each person can hold more than one role."
        actions={
          <Button variant="primary" icon={icons.inviteUser} onClick={onInvite}>
            Invite user
          </Button>
        }
      >
        <Table
          caption="Users"
          captionHidden
          columns={columns}
          rows={team}
          rowKey={(m) => m.user.id}
          state={state}
          errorMessage="We couldn't load your team. Check your connection, then try again."
          onRetry={onRetry}
          loadingRows={6}
          defaultSort={{ key: "name", direction: "ascending" }}
          empty={
            <EmptyState
              illustration="courses"
              headingLevel={3}
              title="Only you so far"
              description="Invite the Course Designers, Domain Reviewers and Viewers on your team."
            />
          }
        />
      </TableSection>

      <TableSection
        title="Audit log"
        description="Invitations, role changes, review decisions, game pack changes and exports."
        actions={
          <span className="screen-filters settings-audit-filters">
            <Select label="Action" placeholder="Any action" options={actions.map((a) => ({ value: a, label: a }))} />
            <Select label="Person" placeholder="Anyone" options={people.map((p) => ({ value: p, label: p }))} />
          </span>
        }
      >
        <Table
          caption="Audit log, newest first"
          captionHidden
          columns={auditColumns}
          rows={audit}
          rowKey={(e) => e.id}
          state={state}
          errorMessage="We couldn't load the audit log."
          onRetry={onRetry}
          defaultSort={{ key: "at", direction: "descending" }}
          empty={
            <EmptyState illustration="history" headingLevel={3} title="Nothing recorded yet" description="Actions by your team appear here as they happen." />
          }
        />
      </TableSection>

      <Dialog
        open={Boolean(invite)}
        onClose={() => onInviteCancel?.()}
        title="Invite a user"
        description="Once invited, they can sign in to ONEBE with this Google account."
        actions={
          <>
            <Button variant="secondary" onClick={onInviteCancel}>
              Cancel
            </Button>
            <Button variant="primary" icon={icons.inviteUser} onClick={onInviteSend} pending={invite?.sending} pendingLabel="Sending invite">
              Send invite
            </Button>
          </>
        }
      >
        {invite && (
          <div className="screen-stack">
            <TextField
              label="Google account email"
              type="email"
              autoComplete="off"
              required
              value={invite.email}
              error={invite.errors?.email}
              onChange={(event) => onInviteChange?.({ ...invite, email: event.target.value })}
            />
            <fieldset className="settings-roles" aria-describedby={invite.errors?.roles ? rolesErrorId : undefined}>
              <legend className="screen-subhead">Roles</legend>
              {invite.errors?.roles && (
                <p id={rolesErrorId} className="settings-error">
                  <Icon icon={icons.error} size="sm" />
                  {invite.errors.roles}
                </p>
              )}
              {ROLES.map((role) => (
                <Checkbox
                  key={role}
                  label={ROLE_LABELS[role]}
                  hint={ROLE_HINTS[role]}
                  checked={invite.roles.includes(role)}
                  onChange={(event) =>
                    onInviteChange?.({
                      ...invite,
                      roles: event.target.checked ? [...invite.roles, role] : invite.roles.filter((r) => r !== role),
                    })
                  }
                />
              ))}
            </fieldset>
          </div>
        )}
      </Dialog>
    </div>
  );
}

function PacksTab({ state, packs = [], coursesPerPack = {}, onTogglePack, onRetry }: S16SettingsProps) {
  const columns: TableColumn<GamePackSummary>[] = [
    { key: "game", header: "Game", sortValue: (p) => p.name, cell: (p) => <span className="screen-strong">{p.name}</span> },
    { key: "patch", header: "Patch", cell: (p) => <span className="screen-numeric">{p.patch_version}</span> },
    {
      key: "status",
      header: "Status",
      sortValue: (p) => String(p.enabled),
      cell: (p) =>
        p.enabled ? (
          <span className="settings-enabled">
            <Icon icon={icons.success} size="sm" />
            Enabled
          </span>
        ) : (
          <span className="screen-small screen-muted">Disabled</span>
        ),
    },
    { key: "courses", header: "Courses", numeric: true, sortValue: (p) => coursesPerPack[p.id] ?? 0, cell: (p) => String(coursesPerPack[p.id] ?? 0) },
    {
      key: "action",
      header: "Action",
      width: "calc(var(--onebe-space-80) + var(--onebe-space-40))",
      cell: (p) => (
        <Button variant="secondary" onClick={() => onTogglePack?.(p.id, !p.enabled)}>
          {p.enabled ? "Disable" : "Enable"}
          <span className="onebe-visually-hidden"> {p.name}</span>
        </Button>
      ),
    },
  ];
  return (
    <div className="screen-stack settings-tab">
      <TableSection
        title="Game packs"
        description="A pack is a game's knowledge base for one patch. Designers can only start courses for enabled packs; disabling a pack keeps its courses."
      >
        <Table
          caption="Game packs"
          captionHidden
          columns={columns}
          rows={packs}
          rowKey={(p) => p.id}
          state={state}
          errorMessage="We couldn't load the game packs."
          onRetry={onRetry}
          loadingRows={3}
          empty={
            <EmptyState
              illustration="assets"
              headingLevel={3}
              title="No game packs installed"
              description="Packs are added by your platform team, one per game and patch. Courses can be created once a pack is installed and enabled."
            />
          }
        />
      </TableSection>
    </div>
  );
}

function CostTab({ state, cost, models = [], onRetry }: S16SettingsProps) {
  const rows = cost?.rows ?? [];
  const courseTotal = rows.reduce((sum, r) => sum + r.cost, 0);
  const total = courseTotal + (cost?.platform_usd ?? 0);
  const budget = cost?.budget_usd ?? 0;
  const columns: TableColumn<CostRow>[] = [
    { key: "course", header: "Course", sortValue: (r) => r.course, cell: (r) => r.course },
    { key: "runs", header: "Runs", numeric: true, sortValue: (r) => r.runs, cell: (r) => String(r.runs) },
    { key: "gpu", header: "GPU-seconds", numeric: true, sortValue: (r) => r.gpu_seconds, cell: (r) => formatCount(r.gpu_seconds) },
    { key: "cost", header: "Est. cost", numeric: true, sortValue: (r) => r.cost, cell: (r) => formatUsd(r.cost) },
  ];
  const modelColumns: TableColumn<ModelInUse>[] = [
    { key: "role", header: "Used for", cell: (m) => m.role },
    {
      key: "name",
      header: "Model",
      cell: (m) => (
        <span className="settings-person">
          <span className="screen-strong">{m.name}</span>
          <span className="screen-caption">{m.model_id}</span>
        </span>
      ),
    },
    { key: "licence", header: "Licence", cell: (m) => <span className="screen-chip">{m.licence}</span> },
  ];

  return (
    <div className="screen-stack screen-stack--loose settings-tab">
      <Panel title={cost ? `Cost in ${cost.month}` : "Cost this month"} description="Estimated from GPU time and platform usage, against the monthly budget.">
        {state === "ready" && cost ? (
          <div className="settings-budget">
            <Meter label="Cost this month" value={total} max={budget} valueText={`${formatUsd(total)} of ${formatUsd(budget)} budget`} />
            <p className="screen-small screen-muted">
              {formatUsd(courseTotal)} from course generation and {formatUsd(cost.platform_usd)} from shared services (hosting, storage and database).
              GPUs scale to zero when idle.
            </p>
          </div>
        ) : state === "loading" ? (
          <div className="settings-budget" role="status" aria-busy="true">
            <span className="onebe-visually-hidden">Loading this month&apos;s cost</span>
            <Skeleton shape="block" height="var(--onebe-space-12)" />
            <Skeleton shape="text" width="60%" />
          </div>
        ) : (
          <p className="screen-small screen-muted">Cost is shown once the course list loads.</p>
        )}
      </Panel>

      <TableSection title="Cost by course">
        <Table
          caption="Cost by course this month"
          captionHidden
          columns={columns}
          rows={rows}
          rowKey={(r) => r.course}
          state={state}
          errorMessage="We couldn't load this month's cost."
          onRetry={onRetry}
          loadingRows={5}
          defaultSort={{ key: "cost", direction: "descending" }}
          empty={
            <EmptyState
              illustration="history"
              headingLevel={3}
              title="No generation runs this month"
              description="Course costs appear here when a plan, full or regeneration run finishes."
            />
          }
        />
      </TableSection>

      <TableSection title="Models in use" description="Open-weight models only, each with a licence that allows commercial use.">
        <Table caption="Models in use" captionHidden columns={modelColumns} rows={models} rowKey={(m) => m.model_id} state={state} empty={null} />
      </TableSection>
    </div>
  );
}

/** A titled table section: the table draws its own frame, so the heading sits above it, not in a panel. */
function TableSection({ title, description, actions, children }: { title: string; description?: string; actions?: ReactNode; children: ReactNode }) {
  const id = useId();
  return (
    <section className="screen-stack screen-stack--tight" aria-labelledby={id}>
      <div className="screen-toolbar">
        <div className="settings-section-head">
          <h2 id={id} className="screen-section-title">
            {title}
          </h2>
          {description && <p className="screen-small screen-muted">{description}</p>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  );
}
