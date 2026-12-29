"use client";

import { useEffect, useState } from "react";

import {
  addUser,
  currentSession,
  ensureSeeded,
  listUsers,
  removeUser,
  setUserPassword,
  type LocalUser,
} from "@/lib/auth";

/** Users & Access — list users, add users, reset passwords. Admins only. */
export function AdminUsers() {
  const [users, setUsers] = useState<LocalUser[]>([]);
  const [me, setMe] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"admin" | "user">("user");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Change-own-password fields
  const [cur, setCur] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");

  const refresh = () => {
    setUsers(listUsers());
    setMe(currentSession()?.email ?? "");
  };

  useEffect(() => {
    void ensureSeeded().then(refresh);
  }, []);

  const add = async () => {
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const res = await addUser(email, password, role);
      if (!res.ok) {
        setError(res.error ?? "Could not add user.");
        return;
      }
      setNotice(`Added ${email.trim().toLowerCase()} (${role}).`);
      setEmail("");
      setPassword("");
      refresh();
    } finally {
      setBusy(false);
    }
  };

  const resetPw = async (target: string) => {
    const np = window.prompt(`New password for ${target} (6+ characters):`);
    if (np === null) return;
    setError(null);
    setNotice(null);
    const res = await setUserPassword(target, np);
    if (!res.ok) setError(res.error ?? "Password change failed.");
    else setNotice(`Password updated for ${target}.`);
    refresh();
  };

  const del = (target: string) => {
    if (target.toLowerCase() === me.toLowerCase()) {
      setError("You cannot remove your own account while signed in.");
      return;
    }
    if (!window.confirm(`Remove ${target}? They will lose access immediately.`)) return;
    setError(null);
    setNotice(null);
    const res = removeUser(target);
    if (!res.ok) setError(res.error ?? "Remove failed.");
    else setNotice(`Removed ${target}.`);
    refresh();
  };

  const changeMine = async () => {
    setError(null);
    setNotice(null);
    if (next !== confirm) {
      setError("New passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      const { verifyCredentials } = await import("@/lib/auth");
      const ok = await verifyCredentials(me, cur);
      if (!ok) {
        setError("Current password is incorrect.");
        return;
      }
      const res = await setUserPassword(me, next);
      if (!res.ok) {
        setError(res.error ?? "Password change failed.");
        return;
      }
      setNotice("Your password was changed.");
      setCur("");
      setNext("");
      setConfirm("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="card-soft p-5">
      <h2 className="text-[16px] font-semibold">Users &amp; Access</h2>
      <p className="muted mt-1 text-[13px]">
        Accounts sign in on the MineralIntel login page. Admins can add users and
        reset passwords here.
      </p>

      {error && (
        <p className="mt-3 text-[13px] font-medium" style={{ color: "var(--red)" }}>
          {error}
        </p>
      )}
      {notice && (
        <p className="mt-3 text-[13px] font-medium" style={{ color: "var(--green)" }}>
          {notice}
        </p>
      )}

      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[520px] text-left text-[13px]">
          <thead>
            <tr className="muted border-b" style={{ borderColor: "var(--line-soft)" }}>
              <th className="py-2 pr-3 font-medium">Email</th>
              <th className="py-2 pr-3 font-medium">Role</th>
              <th className="py-2 pr-3 font-medium">Added</th>
              <th className="py-2 font-medium">Actions</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.email} className="border-b" style={{ borderColor: "var(--line-soft)" }}>
                <td className="py-2 pr-3">
                  {u.email}
                  {u.email.toLowerCase() === me.toLowerCase() && (
                    <span className="pill pill-blue ml-2">you</span>
                  )}
                </td>
                <td className="py-2 pr-3">{u.role}</td>
                <td className="muted py-2 pr-3">{u.createdAt.slice(0, 10)}</td>
                <td className="flex gap-2 py-2">
                  <button type="button" className="btn-ghost" onClick={() => void resetPw(u.email)}>
                    Reset password
                  </button>
                  <button type="button" className="btn-ghost" onClick={() => del(u.email)}>
                    Remove
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mt-5 grid gap-5 md:grid-cols-2">
        <div>
          <h3 className="text-[14px] font-semibold">Add user</h3>
          <label className="mt-2 block text-[13px] font-medium">
            Email
            <input
              className="input mt-1 w-full"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="teammate@mineralintel.in"
              autoComplete="off"
            />
          </label>
          <label className="mt-2 block text-[13px] font-medium">
            Temporary password
            <input
              className="input mt-1 w-full"
              type="text"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="6+ characters"
              autoComplete="off"
            />
          </label>
          <label className="mt-2 block text-[13px] font-medium">
            Role
            <select
              className="input mt-1 w-full"
              value={role}
              onChange={(e) => setRole(e.target.value as "admin" | "user")}
            >
              <option value="user">user</option>
              <option value="admin">admin</option>
            </select>
          </label>
          <button type="button" className="btn-primary mt-3" disabled={busy} onClick={() => void add()}>
            {busy ? "Adding…" : "Add user"}
          </button>
        </div>
        <div>
          <h3 className="text-[14px] font-semibold">Change my password</h3>
          <label className="mt-2 block text-[13px] font-medium">
            Current password
            <input
              className="input mt-1 w-full"
              type="password"
              value={cur}
              onChange={(e) => setCur(e.target.value)}
              autoComplete="current-password"
            />
          </label>
          <label className="mt-2 block text-[13px] font-medium">
            New password
            <input
              className="input mt-1 w-full"
              type="password"
              value={next}
              onChange={(e) => setNext(e.target.value)}
              autoComplete="new-password"
            />
          </label>
          <label className="mt-2 block text-[13px] font-medium">
            Confirm new password
            <input
              className="input mt-1 w-full"
              type="password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              autoComplete="new-password"
            />
          </label>
          <button
            type="button"
            className="btn-primary mt-3"
            disabled={busy || !cur || !next || !confirm}
            onClick={() => void changeMine()}
          >
            {busy ? "Saving…" : "Change password"}
          </button>
        </div>
      </div>
    </section>
  );
}
