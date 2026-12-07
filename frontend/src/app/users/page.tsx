"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, ErrorBanner, inputClass, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function UsersPage() {
  const [users, setUsers] = useState<any[]>([]);
  const [roles, setRoles] = useState<string[]>([]);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [roleName, setRoleName] = useState("Sales User");
  const [error, setError] = useState("");

  const load = () => {
    apiFetch("/api/users").then((r) => {
      setUsers(r.items || []);
      setRoles(r.roles || []);
    }).catch((e) => setError(e.message));
  };

  useEffect(() => {
    load();
  }, []);

  const createUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/api/users", {
        method: "POST",
        body: JSON.stringify({ email, full_name: fullName, password, role_name: roleName }),
      });
      setEmail("");
      setFullName("");
      setPassword("");
      load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const toggleActive = async (id: string, isActive: boolean) => {
    await apiFetch(`/api/users/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: !isActive }),
    });
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="User & Role Management"
        subtitle="Manage role-based access control (Administrator, Manager, Sales User, Read-only User)."
        breadcrumbs={[{ label: "Diagnostics & Governance" }, { label: "User Management" }]}
      />
      {error && <div className="mb-4"><ErrorBanner message={error} /></div>}

      <Card title="Create User" className="mb-6">
        <form onSubmit={createUser} className="grid grid-cols-1 sm:grid-cols-4 gap-2.5">
          <input required type="email" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} className={inputClass} />
          <input required placeholder="Full Name" value={fullName} onChange={(e) => setFullName(e.target.value)} className={inputClass} />
          <input required type="password" placeholder="Password (min 8)" value={password} onChange={(e) => setPassword(e.target.value)} className={inputClass} />
          <select value={roleName} onChange={(e) => setRoleName(e.target.value)} className={inputClass}>
            {(roles.length ? roles : ["Administrator", "Manager", "Sales User", "Read-only User"]).map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
          <Button type="submit" className="sm:col-span-4">Create User</Button>
        </form>
      </Card>

      <Card title={`Users (${users.length})`}>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead><tr className="border-b border-subtle text-ink-muted"><th className="py-2">Name</th><th>Email</th><th>Role</th><th>Status</th><th>Action</th></tr></thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="border-b border-subtle">
                  <td className="py-2.5 font-medium text-ink-primary">{u.full_name}</td>
                  <td className="text-ink-secondary">{u.email}</td>
                  <td><Badge variant="info">{u.role_name}</Badge></td>
                  <td><Badge variant={u.is_active ? "success" : "danger"}>{u.is_active ? "Active" : "Disabled"}</Badge></td>
                  <td>
                    <Button size="sm" variant="secondary" onClick={() => toggleActive(u.id, Boolean(u.is_active))}>
                      {u.is_active ? "Disable" : "Enable"}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </AppShell>
  );
}
