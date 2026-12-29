"use client";

/**
 * Local account store for MineralIntel (single-machine demo/admin build).
 *
 * - Configure an optional seeded admin via frontend/.env.local:
 *     NEXT_PUBLIC_ADMIN_EMAIL=admin@mineralintel.local
 *     NEXT_PUBLIC_ADMIN_PASSWORD=<choose-a-strong-password>
 *   Never commit real credentials to source control.
 * - Passwords are never stored in plain text (SHA-256 via crypto.subtle).
 * - Extra users + password changes are managed from /admin (Users & Access).
 * - NOTE: localStorage auth is demo-grade (per-browser). When you later add
 *   Supabase/backend auth, replace verify() and keep the same session keys.
 */

export interface LocalUser {
  email: string;
  passHash: string;
  role: "admin" | "user";
  createdAt: string;
}

const USERS_KEY = "mi-users";
const AUTH_KEY = "mi-auth";
const USER_KEY = "mi-user";
const ROLE_KEY = "mi-role";

export const ADMIN_EMAIL = norm(
  process.env.NEXT_PUBLIC_ADMIN_EMAIL ?? "admin@mineralintel.local",
);
const ADMIN_SEED_PASSWORD = process.env.NEXT_PUBLIC_ADMIN_PASSWORD ?? "";

function norm(email: string): string {
  return email.trim().toLowerCase();
}

/** SHA-256 hex; falls back to a non-crypto hash only if subtle is missing. */
export async function hashPassword(password: string): Promise<string> {
  try {
    const subtle = window.crypto?.subtle;
    if (subtle) {
      const bytes = await subtle.digest(
        "SHA-256",
        new TextEncoder().encode(`mineralintel::${password}`),
      );
      return Array.from(new Uint8Array(bytes))
        .map((b) => b.toString(16).padStart(2, "0"))
        .join("");
    }
  } catch {
    /* fall through to fallback */
  }
  let h1 = 0xdeadbeef;
  let h2 = 0x41c6ce57;
  const s = `mineralintel::${password}`;
  for (let i = 0; i < s.length; i++) {
    const ch = s.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 2654435761);
    h2 = Math.imul(h2 ^ ch, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return `fb-${(h2 >>> 0).toString(16)}${(h1 >>> 0).toString(16)}`;
}

function readStore(): LocalUser[] {
  try {
    const raw = localStorage.getItem(USERS_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (u): u is LocalUser =>
        typeof u === "object" &&
        u !== null &&
        typeof (u as LocalUser).email === "string" &&
        typeof (u as LocalUser).passHash === "string",
    );
  } catch {
    return [];
  }
}

function writeStore(users: LocalUser[]): void {
  localStorage.setItem(USERS_KEY, JSON.stringify(users));
}

/** Seed the admin account on first use when NEXT_PUBLIC_ADMIN_PASSWORD is set. */
export async function ensureSeeded(): Promise<LocalUser[]> {
  const users = readStore();
  if (!ADMIN_SEED_PASSWORD) return users;
  if (users.some((u) => norm(u.email) === ADMIN_EMAIL)) return users;
  const seeded: LocalUser[] = [
    {
      email: ADMIN_EMAIL,
      passHash: await hashPassword(ADMIN_SEED_PASSWORD),
      role: "admin",
      createdAt: new Date().toISOString(),
    },
    ...users,
  ];
  writeStore(seeded);
  return seeded;
}

export function listUsers(): LocalUser[] {
  return readStore();
}

/** Returns the user on success, null on bad email/password. */
export async function verifyCredentials(
  email: string,
  password: string,
): Promise<LocalUser | null> {
  const users = await ensureSeeded();
  const found = users.find((u) => norm(u.email) === norm(email));
  if (!found) return null;
  const hash = await hashPassword(password);
  return hash === found.passHash ? found : null;
}

export async function addUser(
  email: string,
  password: string,
  role: "admin" | "user" = "user",
): Promise<{ ok: boolean; error?: string }> {
  const clean = norm(email);
  if (!/.+@.+\..+/.test(clean)) return { ok: false, error: "Enter a valid email address." };
  if (password.length < 6) return { ok: false, error: "Password must be 6+ characters." };
  const users = await ensureSeeded();
  if (users.some((u) => norm(u.email) === clean)) {
    return { ok: false, error: "That email already has an account." };
  }
  users.push({
    email: clean,
    passHash: await hashPassword(password),
    role,
    createdAt: new Date().toISOString(),
  });
  writeStore(users);
  return { ok: true };
}

export async function setUserPassword(
  email: string,
  newPassword: string,
): Promise<{ ok: boolean; error?: string }> {
  if (newPassword.length < 6) return { ok: false, error: "Password must be 6+ characters." };
  const users = await ensureSeeded();
  const idx = users.findIndex((u) => norm(u.email) === norm(email));
  if (idx < 0) return { ok: false, error: "User not found." };
  users[idx] = { ...users[idx], passHash: await hashPassword(newPassword) };
  writeStore(users);
  return { ok: true };
}

export function removeUser(email: string): { ok: boolean; error?: string } {
  const users = readStore();
  const target = users.find((u) => norm(u.email) === norm(email));
  if (!target) return { ok: false, error: "User not found." };
  if (target.role === "admin" && users.filter((u) => u.role === "admin").length <= 1) {
    return { ok: false, error: "Cannot remove the last admin." };
  }
  writeStore(users.filter((u) => norm(u.email) !== norm(email)));
  return { ok: true };
}

/* ---------- session (kept compatible with AppShell's mi-auth gate) ---------- */

export function startSession(user: LocalUser): void {
  try {
    localStorage.setItem(AUTH_KEY, "analyst");
    localStorage.setItem(USER_KEY, user.email);
    localStorage.setItem(ROLE_KEY, user.role);
  } catch {
    /* storage unavailable */
  }
}

export function clearSession(): void {
  try {
    localStorage.removeItem(AUTH_KEY);
    localStorage.removeItem(USER_KEY);
    localStorage.removeItem(ROLE_KEY);
  } catch {
    /* ignore */
  }
}

export function currentSession(): { email: string; role: string } | null {
  try {
    if (localStorage.getItem(AUTH_KEY) !== "analyst") return null;
    const email = localStorage.getItem(USER_KEY);
    if (!email) return null;
    return { email, role: localStorage.getItem(ROLE_KEY) ?? "user" };
  } catch {
    return null;
  }
}

export function isAdminSession(): boolean {
  return currentSession()?.role === "admin";
}
