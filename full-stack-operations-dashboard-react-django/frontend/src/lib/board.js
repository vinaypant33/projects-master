// Work order board: columns by status, ordered for the floor (critical and
// overdue first), plus labels for the actions the API says are allowed.

export const COLUMNS = [
  { status: "planned", title: "Planned" },
  { status: "in_progress", title: "In progress" },
  { status: "blocked", title: "Blocked" },
  { status: "done", title: "Done" },
];

export const ACTION_LABELS = { start: "Start", block: "Block", unblock: "Resume", complete: "Complete",
                               cancel: "Cancel", reopen: "Reopen" };
export const NEEDS_NOTE = new Set(["block", "cancel"]);

export function groupByStatus(workOrders) {
  const columns = Object.fromEntries(COLUMNS.map((c) => [c.status, []]));
  for (const wo of workOrders) if (columns[wo.status]) columns[wo.status].push(wo);
  for (const list of Object.values(columns)) {
    list.sort((a, b) => (b.is_late - a.is_late) || (b.priority - a.priority) || a.due_at.localeCompare(b.due_at));
  }
  return columns;
}

export function progress(wo) {
  if (!wo.units_planned) return null;
  return Math.min(1, wo.units_done / wo.units_planned);
}
