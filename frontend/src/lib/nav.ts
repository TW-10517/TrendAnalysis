export type NavItem = { to: string; label: string }
export type NavGroup = { title: string; items: NavItem[] }

export const NAV: NavGroup[] = [
  {
    title: "ANALYZE",
    items: [
      { to: "/", label: "Overview" },
      { to: "/heatmap", label: "Heatmap" },
      { to: "/responses", label: "Responses" },
      { to: "/citations", label: "Citations" },
      { to: "/sites", label: "Site actions" },
      { to: "/compare", label: "Compare months" },
      { to: "/competitors", label: "Competitors" },
    ],
  },
  {
    title: "OPERATE",
    items: [
      { to: "/ask", label: "Ask now" },
      { to: "/run", label: "Run survey" },
      { to: "/questions", label: "Questions" },
      { to: "/reports", label: "Reports" },
      { to: "/settings", label: "Settings" },
    ],
  },
]
