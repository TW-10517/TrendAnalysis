import { useEffect, useState } from "react"
import { Card, CardHeader } from "../components/cards/Card"

type Brand = {
  name: string
  aliases: string[]
  group: string
  approved: boolean
  context_rule: string
  color: string
}
type AITarget = { id: string; name: string; kind: string; allowed_modes: string[]; display_order: number }
type Domain = { domain: string; citation_type: string; site_category: string; operator: string }

const TABS = ["Brands", "AI targets", "Domains", "Local model"] as const
type Tab = (typeof TABS)[number]

export function Settings() {
  const [tab, setTab] = useState<Tab>("Brands")
  return (
    <div className="space-y-4">
      <Card className="p-2">
        <div className="flex gap-1">
          {TABS.map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              data-testid={`settings-tab-${t}`}
              className={
                "rounded-md px-3 py-1.5 text-[12px] " +
                (tab === t
                  ? "bg-[var(--color-accent-tint)] font-medium text-[var(--color-accent)]"
                  : "text-[var(--color-ink-2)] hover:bg-[var(--color-line-soft)]")
              }
            >
              {t}
            </button>
          ))}
        </div>
      </Card>
      {tab === "Brands" && <BrandsPanel />}
      {tab === "AI targets" && <AITargetsPanel />}
      {tab === "Domains" && <DomainsPanel />}
      {tab === "Local model" && <LocalModelPanel />}
    </div>
  )
}

// ---- Brands --------------------------------------------------------------

function BrandsPanel() {
  const [brands, setBrands] = useState<Brand[] | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const load = () => {
    setErr(null)
    fetch("/api/settings/brands")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${r.status}`))))
      .then(setBrands)
      .catch((e) => setErr(String(e)))
  }
  useEffect(load, [])

  const approve = async (name: string) => {
    await fetch(`/api/settings/brands/${encodeURIComponent(name)}`, {
      method: "PATCH",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ approved: true }),
    })
    load()
  }

  const unapproved = (brands ?? []).filter((b) => !b.approved)

  return (
    <div className="space-y-4">
      {unapproved.length > 0 && (
        <Card data-testid="brands-review">
          <CardHeader title={`Approve ${unapproved.length} unknown brand(s)`} />
          <ul className="divide-y divide-[var(--color-line-soft)]">
            {unapproved.map((b) => (
              <li key={b.name} className="flex items-center gap-3 px-4 py-2 text-[12px]">
                <span className="font-medium text-[var(--color-ink)]">{b.name}</span>
                <span className="text-[var(--color-faint)]">{b.aliases.join(", ")}</span>
                <button
                  type="button"
                  onClick={() => approve(b.name)}
                  data-testid={`approve-${b.name}`}
                  className="ml-auto rounded-md border border-[var(--color-line)] px-2 py-0.5 text-[11px] text-[var(--color-accent)] hover:bg-[var(--color-accent-tint)]"
                >
                  Approve
                </button>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {err && <ErrorCard message={err} />}

      <Card>
        <CardHeader title={`Brand dictionary (${brands?.length ?? 0})`} action={<AddBrandButton onAdded={load} />} />
        <div className="overflow-x-auto">
          <table className="w-full text-[12px]">
            <thead>
              <tr className="border-b border-[var(--color-line)] text-left text-[var(--color-muted)]">
                <th className="px-4 py-2 font-medium">Name</th>
                <th className="px-4 py-2 font-medium">Group</th>
                <th className="px-4 py-2 font-medium">Aliases</th>
                <th className="px-4 py-2 font-medium">Context rule</th>
                <th className="px-4 py-2 font-medium">Colour</th>
                <th className="px-4 py-2"></th>
              </tr>
            </thead>
            <tbody>
              {(brands ?? []).map((b) => (
                <BrandRow key={b.name} brand={b} onSaved={load} />
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function BrandRow({ brand, onSaved }: { brand: Brand; onSaved: () => void }) {
  const [aliases, setAliases] = useState(brand.aliases.join(", "))
  const [group, setGroup] = useState(brand.group)
  const [color, setColor] = useState(brand.color)
  const [saving, setSaving] = useState(false)

  const changed =
    aliases !== brand.aliases.join(", ") || group !== brand.group || color !== brand.color

  const save = async () => {
    setSaving(true)
    try {
      await fetch(`/api/settings/brands/${encodeURIComponent(brand.name)}`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          aliases: aliases.split(",").map((a) => a.trim()).filter(Boolean),
          group,
          color,
        }),
      })
      onSaved()
    } finally { setSaving(false) }
  }

  return (
    <tr data-testid={`brand-row-${brand.name}`}>
      <td className="px-4 py-2 font-medium text-[var(--color-ink)]">{brand.name}</td>
      <td className="px-4 py-2">
        <input
          value={group}
          onChange={(e) => setGroup(e.target.value)}
          className="w-28 rounded-md border border-[var(--color-line)] px-1 py-0.5 text-[12px]"
        />
      </td>
      <td className="px-4 py-2">
        <input
          value={aliases}
          onChange={(e) => setAliases(e.target.value)}
          data-testid={`brand-aliases-${brand.name}`}
          className="w-full min-w-[12rem] rounded-md border border-[var(--color-line)] px-1 py-0.5 text-[12px]"
        />
      </td>
      <td className="px-4 py-2 text-[var(--color-faint)]">{brand.context_rule || "—"}</td>
      <td className="px-4 py-2">
        <input
          value={color}
          onChange={(e) => setColor(e.target.value)}
          placeholder="#0D9488"
          className="w-24 rounded-md border border-[var(--color-line)] px-1 py-0.5 text-[12px]"
        />
      </td>
      <td className="whitespace-nowrap px-4 py-2 text-right">
        <button
          type="button"
          onClick={save}
          disabled={!changed || saving}
          data-testid={`brand-save-${brand.name}`}
          className="rounded-md bg-[var(--color-accent)] px-2 py-0.5 text-[11px] font-medium text-white disabled:cursor-not-allowed disabled:opacity-40"
        >
          {saving ? "…" : "Save"}
        </button>
      </td>
    </tr>
  )
}

function AddBrandButton({ onAdded }: { onAdded: () => void }) {
  const [open, setOpen] = useState(false)
  const [name, setName] = useState("")
  const [group, setGroup] = useState("other")
  const [err, setErr] = useState<string | null>(null)
  const add = async () => {
    setErr(null)
    const r = await fetch(`/api/settings/brands?name=${encodeURIComponent(name.trim())}`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ aliases: [name.trim()], group, approved: true }),
    })
    if (!r.ok) { setErr(`${r.status}: ${await r.text()}`); return }
    setOpen(false); setName(""); setGroup("other"); onAdded()
  }
  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        data-testid="brand-add"
        className="rounded-md border border-[var(--color-line)] px-2 py-0.5 text-[11px] text-[var(--color-ink-2)] hover:bg-[var(--color-line-soft)]"
      >
        + Add
      </button>
    )
  }
  return (
    <div className="flex items-center gap-2 text-[12px]">
      <input
        value={name}
        onChange={(e) => setName(e.target.value)}
        placeholder="Name"
        data-testid="brand-add-name"
        className="rounded-md border border-[var(--color-line)] px-1 py-0.5 text-[12px]"
      />
      <input
        value={group}
        onChange={(e) => setGroup(e.target.value)}
        placeholder="group"
        className="w-28 rounded-md border border-[var(--color-line)] px-1 py-0.5 text-[12px]"
      />
      <button
        type="button"
        onClick={add}
        disabled={!name.trim()}
        data-testid="brand-add-save"
        className="rounded-md bg-[var(--color-accent)] px-2 py-0.5 text-[11px] font-medium text-white disabled:opacity-40"
      >
        Save
      </button>
      <button type="button" onClick={() => setOpen(false)} className="text-[11px] text-[var(--color-muted)]">Cancel</button>
      {err && <span className="text-[11px] text-[var(--color-alert)]">{err}</span>}
    </div>
  )
}

// ---- AI targets ----------------------------------------------------------

const MODES = ["assisted", "agent", "automatic"] as const

function AITargetsPanel() {
  const [targets, setTargets] = useState<AITarget[] | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const load = () => {
    setErr(null)
    fetch("/api/settings/ai-targets")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${r.status}`))))
      .then(setTargets)
      .catch((e) => setErr(String(e)))
  }
  useEffect(load, [])

  const toggle = async (ai: AITarget, mode: string) => {
    const next = ai.allowed_modes.includes(mode)
      ? ai.allowed_modes.filter((m) => m !== mode)
      : [...ai.allowed_modes, mode]
    if (next.length === 0) return  // backend requires ≥1
    await fetch(`/api/settings/ai-targets/${ai.id}`, {
      method: "PATCH",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ allowed_modes: next }),
    })
    load()
  }

  if (err) return <ErrorCard message={err} />

  return (
    <Card>
      <CardHeader title="Collector mode per AI" />
      <div className="overflow-x-auto">
        <table className="w-full text-[12px]">
          <thead>
            <tr className="border-b border-[var(--color-line)] text-left text-[var(--color-muted)]">
              <th className="px-4 py-2 font-medium">AI</th>
              {MODES.map((m) => <th key={m} className="px-4 py-2 font-medium capitalize">{m}</th>)}
            </tr>
          </thead>
          <tbody>
            {(targets ?? []).map((a) => (
              <tr key={a.id} data-testid={`ai-row-${a.id}`}>
                <td className="px-4 py-2 font-medium text-[var(--color-ink)]">
                  <div>{a.name}</div>
                  <div className="tabular text-[11px] text-[var(--color-faint)]">{a.id}</div>
                </td>
                {MODES.map((m) => (
                  <td key={m} className="px-4 py-2">
                    <input
                      type="checkbox"
                      checked={a.allowed_modes.includes(m)}
                      onChange={() => toggle(a, m)}
                      data-testid={`ai-${a.id}-${m}`}
                    />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="border-t border-[var(--color-line)] px-4 py-2 text-[11px] text-[var(--color-faint)]">
        Automatic mode requires legal clearance per AI (RISK-001 / T-031). "Ask now" uses the
        automatic adapters regardless of this setting (ad-hoc user action).
      </div>
    </Card>
  )
}

// ---- Domains -------------------------------------------------------------

function DomainsPanel() {
  const [rows, setRows] = useState<Domain[] | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const load = () => {
    setErr(null)
    fetch("/api/settings/domains")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${r.status}`))))
      .then(setRows)
      .catch((e) => setErr(String(e)))
  }
  useEffect(load, [])

  if (err) return <ErrorCard message={err} />

  return (
    <Card>
      <CardHeader title={`Domain labels (${rows?.length ?? 0})`} action={<AddDomainButton onAdded={load} />} />
      <div className="overflow-x-auto">
        <table className="w-full text-[12px]">
          <thead>
            <tr className="border-b border-[var(--color-line)] text-left text-[var(--color-muted)]">
              <th className="px-4 py-2 font-medium">Domain</th>
              <th className="px-4 py-2 font-medium">Citation type</th>
              <th className="px-4 py-2 font-medium">Site category</th>
              <th className="px-4 py-2 font-medium">Operator</th>
            </tr>
          </thead>
          <tbody>
            {(rows ?? []).map((d) => (
              <tr key={d.domain} data-testid={`domain-row-${d.domain}`}>
                <td className="px-4 py-2 font-medium text-[var(--color-ink)]">{d.domain}</td>
                <td className="px-4 py-2 text-[var(--color-ink-2)]">{d.citation_type || "—"}</td>
                <td className="px-4 py-2 text-[var(--color-ink-2)]">{d.site_category || "—"}</td>
                <td className="px-4 py-2 text-[var(--color-ink-3)]">{d.operator || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

function AddDomainButton({ onAdded }: { onAdded: () => void }) {
  const [open, setOpen] = useState(false)
  const [domain, setDomain] = useState("")
  const [category, setCategory] = useState("major_media")
  const [type_, setType] = useState("third_party")
  const save = async () => {
    await fetch(`/api/settings/domains/${encodeURIComponent(domain.trim())}`, {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ citation_type: type_, site_category: category }),
    })
    setOpen(false); setDomain(""); onAdded()
  }
  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        data-testid="domain-add"
        className="rounded-md border border-[var(--color-line)] px-2 py-0.5 text-[11px] text-[var(--color-ink-2)] hover:bg-[var(--color-line-soft)]"
      >
        + Add
      </button>
    )
  }
  return (
    <div className="flex items-center gap-2 text-[12px]">
      <input
        value={domain}
        onChange={(e) => setDomain(e.target.value)}
        placeholder="example.com"
        data-testid="domain-add-name"
        className="rounded-md border border-[var(--color-line)] px-1 py-0.5 text-[12px]"
      />
      <input
        value={type_}
        onChange={(e) => setType(e.target.value)}
        className="w-28 rounded-md border border-[var(--color-line)] px-1 py-0.5 text-[12px]"
      />
      <input
        value={category}
        onChange={(e) => setCategory(e.target.value)}
        className="w-28 rounded-md border border-[var(--color-line)] px-1 py-0.5 text-[12px]"
      />
      <button
        type="button"
        onClick={save}
        disabled={!domain.trim()}
        data-testid="domain-add-save"
        className="rounded-md bg-[var(--color-accent)] px-2 py-0.5 text-[11px] font-medium text-white disabled:opacity-40"
      >
        Save
      </button>
      <button type="button" onClick={() => setOpen(false)} className="text-[11px] text-[var(--color-muted)]">Cancel</button>
    </div>
  )
}

// ---- Local model ---------------------------------------------------------

function LocalModelPanel() {
  const [name, setName] = useState("")
  const [initial, setInitial] = useState("")
  const [saved, setSaved] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    fetch("/api/settings/")
      .then((r) => r.json())
      .then((all) => {
        const v = (all["llm.model"] ?? {}) as { name?: string }
        setName(v.name ?? "qwen2.5:7b")
        setInitial(v.name ?? "qwen2.5:7b")
      })
      .catch((e) => setErr(String(e)))
  }, [])

  const save = async () => {
    setSaved(false); setErr(null)
    const r = await fetch("/api/settings/llm.model", {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ value: { name: name.trim() } }),
    })
    if (!r.ok) { setErr(`${r.status}: ${await r.text()}`); return }
    setInitial(name)
    setSaved(true)
  }

  return (
    <Card className="p-4">
      <div className="text-[13px] font-semibold">Local LLM</div>
      <div className="mt-1 text-[12px] text-[var(--color-muted)]">
        Ollama tag used by the monthly analyser. The "Ask now" flow is rules-only and does not
        call the LLM.
      </div>
      <label className="mt-3 block text-[12px] text-[var(--color-ink-3)]">
        <span className="font-medium">Model tag</span>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          data-testid="llm-model"
          className="mt-1 block w-72 rounded-md border border-[var(--color-line)] px-2 py-1 text-[13px]"
        />
      </label>
      <div className="mt-3 flex items-center gap-3">
        <button
          type="button"
          onClick={save}
          disabled={!name.trim() || name === initial}
          data-testid="llm-save"
          className="rounded-md bg-[var(--color-accent)] px-3 py-1 text-[12px] font-medium text-white disabled:opacity-40"
        >
          Save
        </button>
        {saved && <span className="text-[11px] text-[var(--color-accent)]">Saved.</span>}
        {err && <span className="text-[11px] text-[var(--color-alert)]">{err}</span>}
      </div>
    </Card>
  )
}

function ErrorCard({ message }: { message: string }) {
  return (
    <Card className="p-4" data-testid="settings-error">
      <div className="text-[13px] font-semibold text-[var(--color-alert)]">Could not load</div>
      <div className="text-[12px] text-[var(--color-ink-3)]">{message}</div>
    </Card>
  )
}
