// NOT BUILT LOCALLY - see frontend/README.md
import { useState } from "react";
import { ACTION_LABELS, NEEDS_NOTE, progress } from "../lib/board.js";

export default function WorkOrderCard({ wo, actions = [], onAction, onOpen }) {
  const [pending, setPending] = useState(null);
  const [note, setNote] = useState("");
  const [hours, setHours] = useState(wo.estimated_hours);
  const p = progress(wo);

  function run(action) {
    if (NEEDS_NOTE.has(action) || action === "complete") return setPending(action);
    onAction(wo, action, {});
  }
  function confirm(e) {
    e.preventDefault();
    onAction(wo, pending, pending === "complete" ? { actual_hours: hours } : { note });
    setPending(null);
    setNote("");
  }

  return (
    <article className={`wo prio-${wo.priority} ${wo.is_late ? "late" : ""}`}>
      <header className="row space">
        <button className="link" onClick={() => onOpen(wo)}>WO-{wo.id}</button>
        <span className="small muted">{wo.site.code} - {wo.kind}</span>
      </header>
      <p>{wo.title}</p>
      <p className="small">{wo.assignee ? wo.assignee.name : "Unassigned"} - due {new Date(wo.due_at).toLocaleString()}
        {wo.is_late && <strong className="bad"> - late</strong>}</p>
      {p !== null && <div className="progress" aria-label="units done"><span style={{ width: `${p * 100}%` }} /></div>}
      <div className="row">
        {actions.map((a) => <button key={a} className={a === "cancel" ? "secondary" : ""} onClick={() => run(a)}>{ACTION_LABELS[a]}</button>)}
      </div>
      {pending && (
        <form className="row" onSubmit={confirm}>
          {pending === "complete"
            ? <label>Hours worked <input type="number" min="0" step="0.25" value={hours} onChange={(e) => setHours(e.target.value)} /></label>
            : <input required placeholder={`Why ${pending}?`} value={note} onChange={(e) => setNote(e.target.value)} />}
          <button type="submit">OK</button>
          <button type="button" className="secondary" onClick={() => setPending(null)}>Back</button>
        </form>
      )}
    </article>
  );
}
