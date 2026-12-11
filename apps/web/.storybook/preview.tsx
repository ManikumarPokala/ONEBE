import type { Preview } from "@storybook/react-vite";
import { MemoryRouter } from "react-router";

import "../src/styles.css";
import "./catalogue.css";

// Same page language as the app (index.html), so axe checks what users get.
document.documentElement.lang = "en-IN";

const preview: Preview = {
  parameters: {
    layout: "padded",
    controls: { disable: true },
    actions: { disable: true },
    options: {
      storySort: { order: ["Foundations", "Actions", "Forms", "Feedback", "Data", "Navigation", "Layout"] },
    },
  },
  decorators: [
    (Story, context) => (
      <MemoryRouter initialEntries={[(context.parameters.route as string | undefined) ?? "/"]}>
        <Story />
      </MemoryRouter>
    ),
  ],
};

export default preview;
