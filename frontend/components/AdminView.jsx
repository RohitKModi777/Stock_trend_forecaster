"use client";

import { useEffect, useState } from "react";
import { apiSend, apiSession } from "../lib/auth";
import { apiGet } from "../lib/api";

export function AdminView() {
  const [stats, setStats] = useState(null);
  const [users, setUsers] = useState([]);
  const [health, setHealth] = useState("checking");
  const [error, setError] = useState("");

  async function load() {
    const [statData, userData] = await Promise.all([
      apiSession("/api/admin/stats"),
      apiSession("/api/admin/users"),
    ]);
    setStats(statData);
    setUsers(userData.users || []);
    try {
      await apiGet("/health");
      setHealth("online");
    } catch {
      setHealth("offline");
    }
  }

  useEffect(() => {
    load().catch((err) => setError(err.message));
  }, []);

  async function setActive(user, isActive) {
    await apiSend("POST", `/api/admin/users/${user.id}/active`, { is_active: isActive });
    await load();
  }

  return (
    <>
      <header className="page-head">
        <div>
          <p className="kicker">Admin</p>
          <h1 className="page-title">Accounts and service health</h1>
          <p className="page-sub">Passwords, reset tokens, and confirmation tokens are not shown.</p>
        </div>
      </header>
      {error && <p className="form-error">{error}</p>}
      {stats && (
        <section className="kpi-grid">
          <article className="kpi"><span className="kpi-label">Users</span><strong className="kpi-value">{stats.total_users}</strong></article>
          <article className="kpi"><span className="kpi-label">Confirmed</span><strong className="kpi-value">{stats.verified_users}</strong></article>
          <article className="kpi"><span className="kpi-label">Unconfirmed</span><strong className="kpi-value">{stats.unverified_users}</strong></article>
          <article className="kpi"><span className="kpi-label">Forecast API</span><strong className="kpi-value">{health}</strong></article>
        </section>
      )}
      <article className="card stack-top">
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th></th></tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.id}>
                  <td>{user.full_name}</td>
                  <td>{user.email}</td>
                  <td>{user.role}</td>
                  <td>{user.is_active ? "Active" : "Disabled"} · {user.is_verified ? "Confirmed" : "Unconfirmed"}</td>
                  <td>
                    {user.is_active ? (
                      <button className="btn btn-small" type="button" onClick={() => setActive(user, false)}>Disable</button>
                    ) : (
                      <button className="btn btn-small" type="button" onClick={() => setActive(user, true)}>Enable</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </article>
    </>
  );
}
