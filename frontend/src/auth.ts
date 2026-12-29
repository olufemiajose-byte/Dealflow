// Auth helpers. Dev mode talks to DealFlow's own endpoints. Supabase mode
// signs in and signs up against Supabase Auth, then stores the access token.

export interface AppAuthConfig {
  auth_mode?: string;
  supabase_url?: string;
  supabase_anon_key?: string;
}

export interface AuthResult {
  token?: string;
  needsConfirmation?: boolean;
  message?: string;
}

const CONFIRM_EMAIL_MESSAGE =
  "Check your email to confirm your account, then sign in.";

function trimSlash(url: string) {
  return url.replace(/\/+$/, "");
}

function supabaseError(data: any, fallback: string) {
  const detail =
    data?.error_description ||
    data?.msg ||
    data?.message ||
    (typeof data?.error === "string" ? data.error : "") ||
    (typeof data?.detail === "string" ? data.detail : "");
  return detail || fallback;
}

function supabaseHeaders(anonKey: string) {
  return {
    apikey: anonKey,
    Authorization: `Bearer ${anonKey}`,
    "Content-Type": "application/json",
  };
}

export async function loadAppConfig(): Promise<AppAuthConfig> {
  const res = await fetch("/api/config");
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error("Could not load app configuration.");
  }
  return data;
}

async function readJson(res: Response) {
  return res.json().catch(() => ({}));
}

async function postJson(url: string, headers: Record<string, string>, body: unknown) {
  try {
    return await fetch(url, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("Could not reach the sign-in service. Try again.");
  }
}

export async function signInWithPassword(
  config: AppAuthConfig,
  email: string,
  password: string,
): Promise<AuthResult> {
  if (config.auth_mode === "supabase") {
    const base = trimSlash(config.supabase_url || "");
    const anon = config.supabase_anon_key || "";
    if (!base || !anon) {
      throw new Error("Supabase Auth is not configured on this host.");
    }
    const res = await postJson(
      `${base}/auth/v1/token?grant_type=password`,
      supabaseHeaders(anon),
      { email, password },
    );
    const data = await readJson(res);
    if (!res.ok) {
      throw new Error(supabaseError(data, "Those credentials were not accepted."));
    }
    if (!data.access_token) {
      throw new Error(CONFIRM_EMAIL_MESSAGE);
    }
    return { token: data.access_token };
  }

  const res = await postJson(
    "/api/auth/login",
    { "Content-Type": "application/json" },
    { email, password },
  );
  const data = await readJson(res);
  if (!res.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "Those credentials were not accepted.";
    throw new Error(detail);
  }
  return { token: data.token };
}

export async function signUpWithPassword(
  config: AppAuthConfig,
  email: string,
  password: string,
  fullName: string,
): Promise<AuthResult> {
  if (config.auth_mode === "supabase") {
    const base = trimSlash(config.supabase_url || "");
    const anon = config.supabase_anon_key || "";
    if (!base || !anon) {
      throw new Error("Supabase Auth is not configured on this host.");
    }
    const res = await postJson(
      `${base}/auth/v1/signup`,
      supabaseHeaders(anon),
      {
        email,
        password,
        data: { full_name: fullName },
      },
    );
    const data = await readJson(res);
    if (!res.ok) {
      throw new Error(supabaseError(data, "Could not create that account."));
    }
    const token = data.access_token || data.session?.access_token;
    if (token) {
      return { token };
    }
    return { needsConfirmation: true, message: CONFIRM_EMAIL_MESSAGE };
  }

  const res = await postJson(
    "/api/auth/signup",
    { "Content-Type": "application/json" },
    {
      email,
      password,
      full_name: fullName,
      org_name: fullName,
    },
  );
  const data = await readJson(res);
  if (!res.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "Could not create that account.";
    throw new Error(detail);
  }
  return { token: data.token };
}
