import { useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import { Card, CardHeader } from "../components/cards/Card"

type Question = {
  id: string
  group: "A" | "B" | "C"
  tags: string[]
  active: boolean
  display_order: number
  text: string
  version: number
  versions: number
}

const GROUP_LABEL: Record<string, string> = {
  A: "A · product",
  B: "B · use-case",
  C: "C · comparison",
}

export function Questions() {
  const navigate = useNavigate()
  const [rows, setRows] = useState<Question[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [groupFilter, setGroupFilter] = useState<"" | "A" | "B" | "C">("")
  const [showRetired, setShowRetired] = useState(false)
  const [editing, setEditing] = useState<Question | null>(null)
  const [creating, setCreating] = useState(false)

  const load = () => {
    setError(null)
    const qs = groupFilter ? `?group=${groupFilter}` : ""
    fetch(`/api/questions${qs}`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${r.status}`))))
      .then((data: Question[]) => setRows(data))
      .catch((e) => setError(e instanceof Error ? e.message : String(e)))
  }
  useEffect(load, [groupFilter])

  const visible = (rows ?? []).filter((q) => showRetired || q.active)

  return (
    <div className="space-y-4">
      <Card className="p-4">
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-[12px] text-[var(--color-ink-3)]">
            <span className="font-medium">Group</span>
            <select
              value={groupFilter}
              onChange={(e) => setGroupFilter(e.target.value as "" | "A" | "B" | "C")}
              className="rounded-md border border-[var(--color-line)] px-2 py-1 text-[12px]"
              data-testid="q-group"
            >
              <option value="">All</option>
              <option value="A">A · product</option>
              <option value="B">B · use-case</option>
              <option value="C">C · comparison</option>
            </select>
          </label>
          <label className="flex items-center gap-2 text-[12px] text-[var(--color-ink-3)]">
            <input
              type="checkbox"
              checked={showRetired}
              onChange={(e) => setShowRetired(e.target.checked)}
              data-testid="q-show-retired"
            />
            Show retired
          </label>
          <button
            type="button"
            onClick={() => setCreating(true)}
            data-testid="q-new"
            className="ml-auto rounded-md border border-[var(--color-line)] px-3 py-1 text-[12px] text-[var(--color-ink-2)] hover:bg-[var(--color-line-soft)]"
          >
            + New question
          </button>
        </div>
      </Card>

      {error && (
        <Card className="p-4" data-testid="q-error">
          <div className="text-[13px] font-semibold text-[var(--color-alert)]">Could not load</div>
          <div className="text-[12px] text-[var(--color-ink-3)]">{error}</div>
        </Card>
      )}

      <Card>
        <CardHeader title={`Questions (${visible.length})`} />
        <div className="overflow-x-auto">
          <table className="w-full text-[12px]">
            <thead>
              <tr className="border-b border-[var(--color-line)] text-left text-[var(--color-muted)]">
                <th className="px-4 py-2 font-medium">ID</th>
                <th className="px-4 py-2 font-medium">Group</th>
                <th className="px-4 py-2 font-medium">Text</th>
                <th className="px-4 py-2 font-medium">Tags</th>
                <th className="px-4 py-2 text-right font-medium">Ver.</th>
                <th className="px-4 py-2"></th>
              </tr>
            </thead>
            <tbody>
              {visible.map((q) => (
                <tr
                  key={q.id}
                  data-testid={`q-row-${q.id}`}
                  className={q.active ? "" : "opacity-50"}
                >
                  <td className="tabular px-4 py-2 font-medium text-[var(--color-ink)]">{q.id}</td>
                  <td className="px-4 py-2 text-[var(--color-ink-3)]">{GROUP_LABEL[q.group] ?? q.group}</td>
                  <td className="px-4 py-2 text-[var(--color-ink-2)]">
                    <div className="max-w-xl truncate" title={q.text}>{q.text}</div>
                  </td>
                  <td className="px-4 py-2">
                    <div className="flex flex-wrap gap-1">
                      {(q.tags ?? []).map((t) => (
                        <span key={t} className="rounded-full bg-[var(--color-line-soft)] px-2 py-0.5 text-[10px] text-[var(--color-ink-3)]">
                          {t}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="tabular px-4 py-2 text-right text-[var(--color-ink-3)]">{q.version}</td>
                  <td className="whitespace-nowrap px-4 py-2 text-right">
                    <button
                      type="button"
                      onClick={() => navigate(`/ask?q=${encodeURIComponent(q.text)}`)}
                      data-testid={`q-ask-${q.id}`}
                      className="mr-1 rounded-md border border-[var(--color-line)] px-2 py-0.5 text-[11px] text-[var(--color-accent)] hover:bg-[var(--color-accent-tint)]"
                    >
                      Ask
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditing(q)}
                      data-testid={`q-edit-${q.id}`}
                      className="rounded-md border border-[var(--color-line)] px-2 py-0.5 text-[11px] text-[var(--color-ink-2)] hover:bg-[var(--color-line-soft)]"
                    >
                      Edit
                    </button>
                  </td>
                </tr>
              ))}
              {visible.length === 0 && rows != null && (
                <tr><td colSpan={6} className="px-4 py-6 text-center text-[var(--color-muted)]">No questions.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {editing && (
        <EditDialog
          question={editing}
          onClose={() => setEditing(null)}
          onSaved={() => { setEditing(null); load() }}
        />
      )}
      {creating && (
        <CreateDialog
          onClose={() => setCreating(false)}
          onSaved={() => { setCreating(false); load() }}
        />
      )}
    </div>
  )
}

function EditDialog({
  question,
  onClose,
  onSaved,
}: {
  question: Question
  onClose: () => void
  onSaved: () => void
}) {
  const [text, setText] = useState(question.text)
  const [tags, setTags] = useState((question.tags ?? []).join(", "))
  const [active, setActive] = useState(question.active)
  const [minor, setMinor] = useState(false)
  const [reason, setReason] = useState("")
  const [saving, setSaving] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const changed = text !== question.text
  const needsReason = changed && !minor

  const save = async () => {
    setSaving(true); setErr(null)
    try {
      const body: Record<string, unknown> = {
        active,
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
      }
      if (changed) {
        body.text = text
        body.minor = minor
        if (reason) body.change_reason = reason
      }
      const r = await fetch(`/api/questions/${question.id}`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
      })
      if (!r.ok) { setErr(`${r.status}: ${await r.text()}`); return }
      onSaved()
    } finally { setSaving(false) }
  }

  return (
    <DialogShell title={`Edit ${question.id}`} onClose={onClose} testid="q-edit-dialog">
      <TextArea label="Text" value={text} onChange={setText} rows={3} testid="q-edit-text" />
      <TextField label="Tags (comma-separated)" value={tags} onChange={setTags} />
      <label className="flex items-center gap-2 text-[12px] text-[var(--color-ink-3)]">
        <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} data-testid="q-edit-active" />
        Active (unchecked = retired)
      </label>
      {changed && (
        <>
          <label className="flex items-center gap-2 text-[12px] text-[var(--color-ink-3)]">
            <input type="checkbox" checked={minor} onChange={(e) => setMinor(e.target.checked)} data-testid="q-edit-minor" />
            Minor fix (keep same version)
          </label>
          {needsReason && (
            <TextField label="Change reason" value={reason} onChange={setReason} testid="q-edit-reason" />
          )}
        </>
      )}
      {err && <div className="text-[12px] text-[var(--color-alert)]">{err}</div>}
      <DialogButtons
        onCancel={onClose}
        onSave={save}
        saving={saving}
        disabled={needsReason && !reason.trim()}
      />
    </DialogShell>
  )
}

function CreateDialog({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const [id, setId] = useState("")
  const [group, setGroup] = useState<"A" | "B" | "C">("A")
  const [text, setText] = useState("")
  const [tags, setTags] = useState("")
  const [saving, setSaving] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const save = async () => {
    setSaving(true); setErr(null)
    try {
      const r = await fetch("/api/questions", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          id: id.trim(),
          group,
          text: text.trim(),
          tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
        }),
      })
      if (!r.ok) { setErr(`${r.status}: ${await r.text()}`); return }
      onSaved()
    } finally { setSaving(false) }
  }

  return (
    <DialogShell title="New question" onClose={onClose} testid="q-new-dialog">
      <TextField label="ID (e.g. Q22)" value={id} onChange={setId} testid="q-new-id" />
      <label className="flex items-center gap-2 text-[12px] text-[var(--color-ink-3)]">
        <span className="font-medium">Group</span>
        <select
          value={group}
          onChange={(e) => setGroup(e.target.value as "A" | "B" | "C")}
          className="rounded-md border border-[var(--color-line)] px-2 py-1 text-[12px]"
          data-testid="q-new-group"
        >
          <option value="A">A · product</option>
          <option value="B">B · use-case</option>
          <option value="C">C · comparison</option>
        </select>
      </label>
      <TextArea label="Text" value={text} onChange={setText} rows={3} testid="q-new-text" />
      <TextField label="Tags (comma-separated)" value={tags} onChange={setTags} />
      {err && <div className="text-[12px] text-[var(--color-alert)]">{err}</div>}
      <DialogButtons onCancel={onClose} onSave={save} saving={saving} disabled={!id.trim() || !text.trim()} />
    </DialogShell>
  )
}

function DialogShell({
  title, children, onClose, testid,
}: {
  title: string; children: React.ReactNode; onClose: () => void; testid: string
}) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4" onClick={onClose}>
      <div
        data-testid={testid}
        className="w-full max-w-lg space-y-3 rounded-[var(--radius-card)] bg-[var(--color-surface)] p-5"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="text-[14px] font-semibold text-[var(--color-ink)]">{title}</div>
        {children}
      </div>
    </div>
  )
}

function TextField({
  label, value, onChange, testid,
}: {
  label: string; value: string; onChange: (v: string) => void; testid?: string
}) {
  return (
    <label className="block text-[12px] text-[var(--color-ink-3)]">
      <span className="font-medium">{label}</span>
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        data-testid={testid}
        className="mt-1 block w-full rounded-md border border-[var(--color-line)] px-2 py-1 text-[13px] text-[var(--color-ink)]"
      />
    </label>
  )
}

function TextArea({
  label, value, onChange, rows, testid,
}: {
  label: string; value: string; onChange: (v: string) => void; rows: number; testid?: string
}) {
  return (
    <label className="block text-[12px] text-[var(--color-ink-3)]">
      <span className="font-medium">{label}</span>
      <textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        rows={rows}
        data-testid={testid}
        className="mt-1 block w-full rounded-md border border-[var(--color-line)] px-2 py-1 text-[13px] text-[var(--color-ink)]"
      />
    </label>
  )
}

function DialogButtons({
  onCancel, onSave, saving, disabled,
}: {
  onCancel: () => void; onSave: () => void; saving: boolean; disabled?: boolean
}) {
  return (
    <div className="flex justify-end gap-2 pt-2">
      <button
        type="button"
        onClick={onCancel}
        className="rounded-md border border-[var(--color-line)] px-3 py-1 text-[12px] text-[var(--color-ink-2)] hover:bg-[var(--color-line-soft)]"
      >
        Cancel
      </button>
      <button
        type="button"
        onClick={onSave}
        disabled={saving || disabled}
        data-testid="q-dialog-save"
        className="rounded-md bg-[var(--color-accent)] px-3 py-1 text-[12px] font-medium text-white hover:bg-[var(--color-accent-hover)] disabled:cursor-not-allowed disabled:opacity-50"
      >
        {saving ? "Saving…" : "Save"}
      </button>
    </div>
  )
}
