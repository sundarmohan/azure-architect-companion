import { useEffect, useState, type FormEvent } from "react";
import type { TenantRequest } from "./CloudWorkspace";

const roles = ["viewer", "operator", "administrator"] as const;
type Role = typeof roles[number];
interface User { id: string; username: string; role: Role }
interface ApplicationSettings { display_name: string; timezone: string }

function jsonMutation(method: "POST" | "PATCH", body: unknown): RequestInit {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

export function ManageUsers({ request }: { request: TenantRequest }) {
  const [users, setUsers] = useState<User[]>();
  const [loadingError, setLoadingError] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    void request("/users", { signal: controller.signal }).then(async (response) => {
      if (!response.ok) throw new Error();
      const result: { items: User[] } = await response.json();
      if (!controller.signal.aborted) setUsers(result.items);
    }).catch(() => {
      if (!controller.signal.aborted) setLoadingError(true);
    });
    return () => controller.abort();
  }, [request]);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setNotice("");
    setError("");
    try {
      const response = await request("/users", jsonMutation("POST", Object.fromEntries(new FormData(form))));
      if (response.status === 409) {
        setError("That username is already in use.");
        return;
      }
      if (!response.ok) throw new Error();
      const user: User = await response.json();
      setUsers((current) => [...(current ?? []), user]);
      form.reset();
      setNotice("User created.");
    } catch {
      setError("Could not create the user. Check the fields and try again.");
    } finally {
      setBusy(false);
    }
  }

  async function changeRole(id: string, role: string) {
    setBusy(true);
    setNotice("");
    setError("");
    try {
      const response = await request(`/users/${encodeURIComponent(id)}`, jsonMutation("PATCH", { role }));
      if (!response.ok) throw new Error();
      const updated: User = await response.json();
      setUsers((current) => current?.map((user) => user.id === id ? updated : user));
      setNotice("Role updated.");
    } catch {
      setError("Could not change the role. Verify your access and keep an administrator assigned.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="admin-section" aria-labelledby="manage-users">
    <h2 id="manage-users">Workspace users</h2>
    {loadingError && <p role="alert">Users could not be loaded.</p>}
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!users && !loadingError && <p role="status">Loading users</p>}
    {users?.length === 0 && <p>No users listed.</p>}
    {!!users?.length && <div className="table-scroll">
      <table>
        <thead><tr><th scope="col">Username</th><th scope="col">Role</th></tr></thead>
        <tbody>{users.map((user) => <tr key={user.id}>
          <th scope="row">{user.username}</th>
          <td><select aria-label={`Role for ${user.username}`} value={user.role} disabled={busy}
            onChange={(event) => void changeRole(user.id, event.target.value)}>
            {roles.map((role) => <option key={role}>{role}</option>)}
          </select></td>
        </tr>)}</tbody>
      </table>
    </div>}
    {users && <form className="card field-stack admin-section" onSubmit={(event) => void add(event)}>
      <h3>Add user</h3>
      <label>Username <input name="username" autoComplete="off" required maxLength={120} /></label>
      <label>Initial password <input name="password" type="password" autoComplete="new-password" required minLength={12} maxLength={256} /></label>
      <label>Role <select name="role" defaultValue="viewer">{roles.map((role) => <option key={role}>{role}</option>)}</select></label>
      <button type="submit" disabled={busy}>Create user</button>
    </form>}
  </section>;
}

export function ApplicationSettingsPage({ request, canEdit }: { request: TenantRequest; canEdit: boolean }) {
  const [settings, setSettings] = useState<ApplicationSettings>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    void request("/settings/application", { signal: controller.signal }).then(async (response) => {
      if (!response.ok) throw new Error();
      const current = await response.json() as ApplicationSettings;
      if (!controller.signal.aborted) setSettings(current);
    }).catch(() => {
      if (!controller.signal.aborted) setError("Application settings could not be loaded.");
    });
    return () => controller.abort();
  }, [request]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setSaved(false);
    setError("");
    try {
      const response = await request("/settings/application", jsonMutation("PATCH", settings));
      if (!response.ok) throw new Error();
      setSettings(await response.json() as ApplicationSettings);
      setSaved(true);
    } catch {
      setError("Settings could not be saved. Enter a valid time zone and try again.");
    } finally {
      setBusy(false);
    }
  }

  return <>
    <h1>Application</h1>
    <p className="intro">Workspace display name and default time zone.</p>
    {error && <p role="alert">{error}</p>}
    {!settings && !error && <p role="status">Loading application settings</p>}
    {saved && <p role="status">Settings saved.</p>}
    {settings && <form className="card field-stack" onSubmit={(event) => void save(event)}>
      <label>Display name <input required maxLength={120} readOnly={!canEdit} value={settings.display_name}
        onChange={(event) => setSettings({ ...settings, display_name: event.target.value })} /></label>
      <label>Time zone <input required maxLength={64} readOnly={!canEdit} value={settings.timezone}
        placeholder="Etc/UTC" onChange={(event) => setSettings({ ...settings, timezone: event.target.value })} /></label>
      {canEdit && <button type="submit" disabled={busy}>Save settings</button>}
    </form>}
  </>;
}
