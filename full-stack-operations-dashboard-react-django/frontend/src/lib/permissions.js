// Mirrors Django permissions sent by /api/auth/me, to decide what to show.
// The API enforces them again; this only hides buttons that would fail.

export const can = (me, perm) => Boolean(me && me.permissions.includes(perm));

export function capabilities(me) {
  return {
    planWork: can(me, "operations.add_workorder"),
    assign: can(me, "operations.assign_workorder"),
    allSites: can(me, "operations.view_all_sites"),
    editTargets: can(me, "operations.manage_targets"),
    reportDowntime: can(me, "operations.add_downtime"),
    closeDowntime: can(me, "operations.change_downtime"),
    manageUsers: can(me, "auth.change_user"),
  };
}
