import type { Meta, StoryObj } from "@storybook/react-vite";

import { admin, auditLog, coursesPerPack, gamePacks, models, monthlyCost, NOW, team } from "../fixtures";
import { withFrame } from "../storyFrame";
import { S16Settings } from "./S16Settings";

const meta = {
  title: "Screens/S16-S18 Settings",
  component: S16Settings,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: "/settings/users", frame: { user: admin } },
  args: { tab: "users", state: "ready", now: NOW, team, audit: auditLog, packs: gamePacks, coursesPerPack, cost: monthlyCost, models },
} satisfies Meta<typeof S16Settings>;

export default meta;
type Story = StoryObj<typeof meta>;

/** S16 Users: everyone on the team with roles and status, and the audit log. */
export const Users: Story = {};

/** Invite user: a Google account email and role checkboxes. */
export const InviteDialog: Story = { tags: ["overlay"], args: { invite: { email: "", roles: [] } } };

/** Invite validation: the email and at least one role are required. */
export const InviteErrors: Story = {
  tags: ["overlay"],
  args: {
    invite: {
      email: "devika.nair@coaching",
      roles: [],
      errors: { email: "Enter the full email, for example name@example.com.", roles: "Choose at least one role." },
    },
  },
};

/** Success: the invite is sent; the person is listed as Invited. */
export const InviteSent: Story = {
  args: {
    team: [
      ...team,
      {
        user: { id: "01JUSR000000000000000000009", email: "devika.nair@coaching.example", display_name: "Devika Nair", roles: ["designer"] },
        status: "invited",
      },
    ],
  },
  parameters: { frame: { user: admin, toasts: [{ message: "Invite sent to devika.nair@coaching.example", tone: "success" }] } },
};

/** Users loading. */
export const UsersLoading: Story = { args: { state: "loading" } };

/** Users error: Try again in each table. */
export const UsersLoadError: Story = { args: { state: "error" } };

/** S17 Game packs: patch, status, courses per pack, Enable or Disable. */
export const GamePacks: Story = { args: { tab: "game-packs" }, parameters: { route: "/settings/game-packs" } };

/** Success: the BGMI 3.7 pack was enabled (courses on 3.6 keep their patch; S12 flags the newer one). */
export const PackEnabled: Story = {
  args: {
    tab: "game-packs",
    packs: [{ id: "bgmi-3.7", name: "BGMI", patch_version: "3.7", enabled: true }, ...gamePacks],
    coursesPerPack: { ...coursesPerPack, "bgmi-3.7": 0 },
  },
  parameters: {
    route: "/settings/game-packs",
    frame: { user: admin, toasts: [{ message: "BGMI patch 3.7 enabled. New courses can use it.", tone: "success" }] },
  },
};

/** No packs installed. */
export const GamePacksEmpty: Story = { args: { tab: "game-packs", packs: [] }, parameters: { route: "/settings/game-packs" } };

/** S18 Models and cost: month to date against the budget, cost by course, and the models with their licences. */
export const ModelsAndCost: Story = { args: { tab: "models" }, parameters: { route: "/settings/models" } };

/** No runs this month. */
export const CostEmpty: Story = {
  args: { tab: "models", cost: { ...monthlyCost, rows: [], platform_usd: 1.12 } },
  parameters: { route: "/settings/models" },
};

/** Models and cost loading. */
export const CostLoading: Story = { args: { tab: "models", state: "loading" }, parameters: { route: "/settings/models" } };
