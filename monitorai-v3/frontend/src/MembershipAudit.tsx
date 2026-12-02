import { useEffect, useState } from "react";

interface AuditEvent {
  id: string;
  principal_id: string;
  actor_role: string;
  previous_role: string | null;
  assigned_role: string | null;
  occurred_at: string;
}

export type ReadMembershipAudit = (signal: AbortSignal) => Promise<AuditEvent[]>;

export function MembershipAudit({ read }: { read: ReadMembershipAudit }) {
  const [events, setEvents] = useState<AuditEvent[]>();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    void read(controller.signal).then((records) => {
      if (!controller.signal.aborted) setEvents(records);
    }).catch(() => {
      if (!controller.signal.aborted) setFailed(true);
    });
    return () => controller.abort();
  }, [read]);

  return (
    <>
      <h1>Audit History</h1>
      <p className="intro">The 100 most recent workspace role changes.</p>
      {failed && <p role="alert">Audit history is unavailable. Verify your access and sign in again if needed.</p>}
      {!failed && !events && <p role="status">Loading audit history</p>}
      {events?.length === 0 && <p>No workspace role changes recorded.</p>}
      {!!events?.length && (
        <div className="table-scroll">
          <table>
            <thead><tr><th scope="col">Time</th><th scope="col">User ID</th><th scope="col">Changed by</th>
              <th scope="col">Previous role</th><th scope="col">Assigned role</th></tr></thead>
            <tbody>
              {events.map((event) => (
                <tr key={event.id}>
                  <td><time dateTime={event.occurred_at}>{new Date(event.occurred_at).toLocaleString()}</time></td>
                  <td>{event.principal_id}</td><td>{event.actor_role}</td>
                  <td>{event.previous_role ?? "None"}</td><td>{event.assigned_role ?? "None"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
