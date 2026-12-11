import type { StorybookConfig } from "@storybook/react-vite";

// ONEBE component catalogue (ADR 0013). No addons: the catalogue shows stories, axe and the
// visual regression tests run separately with Playwright against the static build.
const config: StorybookConfig = {
  framework: "@storybook/react-vite",
  stories: ["../src/**/*.stories.@(ts|tsx)"],
  core: {
    disableTelemetry: true,
    disableWhatsNewNotifications: true,
  },
};

export default config;
