export type NavItem = { to: string; label: string; info: string }
export type NavGroup = { title: string; items: NavItem[] }

export const NAV: NavGroup[] = [
  {
    title: "ANALYZE",
    items: [
      {
        to: "/",
        label: "Overview",
        info: "One-glance monthly summary: headline KPIs (mention rate, own-group share, first-place rate, GPU-interpretation rate), brand share-of-voice bars, and the per-AI matrix on expand. The screen a stakeholder opens first — 'is GALLERIA being recommended this month, by whom, versus the competition?' Replaces the old Competitors tab (folded in with the hide-own-group toggle).",
      },
      {
        to: "/heatmap",
        label: "Heatmap",
        info: "Question × AI grid, each cell shaded by the selected metric (mention / first-place / own-group rate). Spots where a question is strong on one AI and weak on another — a view Overview cannot show because it aggregates across questions.",
      },
      {
        to: "/responses",
        label: "Responses",
        info: "Table of every raw answer collected this run with the AI's text, citations, and automatic labels. Click a row to open the detail panel and, if needed, record an override. Every number elsewhere in the dashboard aggregates from this table — this is the ground truth.",
      },
      {
        to: "/citations",
        label: "Citations",
        info: "Every URL the AIs cited, grouped by domain and placement (body / product card / related). Separate from Responses because the business question is different: these are the websites that feed the AIs' answers — the sites worth optimising for.",
      },
      {
        to: "/sites",
        label: "Site to-do",
        info: "Ranked action list for SEO and content teams: sites that are cited but don't mention GALLERIA, or that currently favour competitors. Derived from Citations crossed with brand labels — read this before planning a content update.",
      },
      {
        to: "/compare",
        label: "Compare months",
        info: "Two months side-by-side with KPI deltas — did November improve on October after the Dospara content update? Also lists new and dropped URLs so you can see what the AIs started or stopped citing.",
      },
    ],
  },
  {
    title: "OPERATE",
    items: [
      {
        to: "/ask",
        label: "Ask now",
        info: "Fire one ad-hoc question at one or many AIs, outside the monthly run. Debugging and spot-checks: 'what does ChatGPT say about X right now?' Results are not stored into the monthly dataset.",
      },
      {
        to: "/run",
        label: "Run survey",
        info: "The main monthly workflow. Create a run, pick the collector mode per AI (agent / assisted / import), drive the capture, finish the run. One run = one month × 4 AIs × 21 questions, and everything in ANALYZE renders this run's data.",
      },
      {
        to: "/questions",
        label: "Questions",
        info: "Edit the 21 canonical survey questions, add or retire one, see version history. Changing wording creates a new version so old runs keep rendering against their original question — month-to-month comparisons stay honest.",
      },
      {
        to: "/reports",
        label: "Reports",
        info: "Pick a run → see the publishable bundle (KPIs, executive summary, PDF / PPTX download). Edit the summary and Publish to freeze a snapshot — the published numbers stay fixed even if analysis is re-run later.",
      },
      {
        to: "/settings",
        label: "Settings",
        info: "The config knobs the whole pipeline reads: Brands (name + aliases + group), AI targets and their URLs, Domains (own / competitor / media classification), and the local LLM model. New competitor or new news site? Add it here.",
      },
    ],
  },
]
