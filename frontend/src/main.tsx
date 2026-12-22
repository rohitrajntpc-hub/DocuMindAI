import { type FormEvent, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Documents, type Organization } from "./Documents";
import { Brand, Feedback } from "./ui";
import { checked, emailAddress, loginPassword, newPassword } from "./forms";
import "./style.css";

type User = { id?: string; email: string; organizations: Organization[] };

async function request<T>(path: string, body?: object, token?: string): Promise<T> {
  const headers = new Headers();
  if (body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`/api${path}`, {
    method: body ? "POST" : "GET",
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(
      typeof data.detail === "string" ? data.detail : "Check the form and try again.",
    );
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

const pages = {
  "/register": "Create an account",
  "/forgot-password": "Recover your account",
  "/verify-email": "Verify your email",
  "/reset-password": "Set a new password",
} as const;

function initialEmailToken() {
  const token = new URLSearchParams(location.hash.slice(1)).get("token") ?? "";
  if (token) history.replaceState(null, "", location.pathname);
  return token;
}

export function App() {
  const [emailToken] = useState(initialEmailToken);
  const [restoreSession] = useState(() => location.pathname === "/");
  const [user, setUser] = useState<User>();
  const [accessToken, setAccessToken] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const path = location.pathname;
  const onHome = path === "/";
  const title = pages[path as keyof typeof pages] ?? "Sign in";

  useEffect(() => {
    if (!restoreSession) return;
    let current = true;
    request<{ access_token: string }>("/auth/refresh", {})
      .then(async (session) => ({
        profile: await request<User>("/auth/me", undefined, session.access_token),
        token: session.access_token,
      }))
      .then(({ profile, token }) => {
        if (current) {
          setUser(profile);
          setAccessToken(token);
        }
      })
      .catch(() => {});
    return () => {
      current = false;
    };
  }, [restoreSession]);

  useEffect(() => {
    if (!user) return;
    let current = true;
    const timer = window.setInterval(
      () => {
        request<{ access_token: string }>("/auth/refresh", {})
          .then((session) => {
            if (current) setAccessToken(session.access_token);
          })
          .catch(() => {
            if (current) {
              setUser(undefined);
              setAccessToken("");
            }
          });
      },
      8 * 60 * 1000,
    );
    return () => {
      current = false;
      window.clearInterval(timer);
    };
  }, [user]);

  async function signIn(credentials: {
    email: FormDataEntryValue | null;
    password: FormDataEntryValue | null;
  }) {
    checked(emailAddress, credentials.email);
    checked(loginPassword, credentials.password);
    const { access_token } = await request<{ access_token: string }>("/auth/login", credentials);
    const profile = await request<User>("/auth/me", undefined, access_token);
    if (path === "/register") history.replaceState(null, "", "/");
    setUser(profile);
    setAccessToken(access_token);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    const form = new FormData(event.currentTarget);
    const email = form.get("email");
    const password = form.get("password");

    try {
      if (path === "/register") {
        checked(emailAddress, email);
        checked(newPassword, password);
        const registration = await request<{ status: string }>("/auth/register", {
          email,
          password,
        });
        if (registration.status === "ready") {
          await signIn({ email, password });
        } else {
          setMessage("Check your inbox for a verification link.");
        }
      } else if (path === "/forgot-password") {
        await request("/auth/forgot-password", { email: checked(emailAddress, email) });
        setMessage("If the account exists, a reset link is on its way.");
      } else if (path === "/verify-email") {
        await request("/auth/verify-email", { token: emailToken });
        setMessage("Email verified. You can sign in.");
      } else if (path === "/reset-password") {
        await request("/auth/reset-password", {
          token: emailToken,
          password: checked(newPassword, password),
        });
        setMessage("Password updated. Sign in with your new password.");
      } else {
        await signIn({ email, password });
      }
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Please try again.");
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    try {
      await request("/auth/logout", {});
      setUser(undefined);
      setAccessToken("");
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Please try again.");
    }
  }

  if (user) {
    return (
      <>
        <Documents
          organizations={user.organizations}
          token={accessToken}
          email={user.email}
          userId={user.id}
          onSignOut={signOut}
          onOrganizationNameChange={(id, name) =>
            setUser(
              (current) =>
                current && {
                  ...current,
                  organizations: current.organizations.map((organization) =>
                    organization.id === id ? { ...organization, name } : organization,
                  ),
                },
            )
          }
        />
        <Feedback error={error} />
      </>
    );
  }

  const isEmailLink = path === "/verify-email" || path === "/reset-password";
  const showPassword = path !== "/forgot-password" && path !== "/verify-email";
  return (
    <>
      <header className="auth-header">
        <Brand />
      </header>
      <main className="auth-page">
        <h1>{title}</h1>
        {isEmailLink && !emailToken ? (
          <p role="alert">Open the link from your email to continue.</p>
        ) : (
          <form onSubmit={submit}>
            {!isEmailLink && (
              <label>
                Email
                <input name="email" type="email" autoComplete="email" required />
              </label>
            )}
            {showPassword && (
              <label>
                Password
                <input
                  type="password"
                  name="password"
                  required
                  maxLength={128}
                  minLength={onHome ? undefined : 12}
                  autoComplete={onHome ? "current-password" : "new-password"}
                />
              </label>
            )}
            <button disabled={busy || Boolean(message)}>{busy ? "Working…" : title}</button>
          </form>
        )}
        {message && <p role="status">{message}</p>}
        {error && <p role="alert">{error}</p>}
        <nav aria-label="Account">
          {onHome ? (
            <>
              <a href="/register">Create an account</a>
              <a href="/forgot-password">Forgot password?</a>
            </>
          ) : (
            <a href="/">Sign in</a>
          )}
        </nav>
      </main>
    </>
  );
}

const root = document.getElementById("root");
if (root) createRoot(root).render(<App />);
