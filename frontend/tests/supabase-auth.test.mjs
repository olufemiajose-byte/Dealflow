import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";

import { build } from "esbuild";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "..");

async function loadTsModule(relEntry, outName) {
  const outFile = path.join(frontendRoot, `.tmp-${outName}.mjs`);
  await build({
    entryPoints: [path.join(frontendRoot, relEntry)],
    bundle: true,
    format: "esm",
    outfile: outFile,
    logLevel: "silent",
  });
  try {
    return await import(`${pathToFileURL(outFile).href}?t=${Date.now()}`);
  } finally {
    fs.rmSync(outFile, { force: true });
  }
}

test("login reads /api/config and uses Supabase Auth endpoints in supabase mode", () => {
  const login = fs.readFileSync(path.join(frontendRoot, "src/pages/Login.tsx"), "utf8");
  const auth = fs.readFileSync(path.join(frontendRoot, "src/auth.ts"), "utf8");
  assert.match(login, /loadAppConfig|\/api\/config/);
  assert.match(login, /signInWithPassword/);
  assert.match(login, /signUpWithPassword/);
  assert.match(login, /auth_mode === "supabase"|authConfig.auth_mode === "supabase"/);
  assert.match(auth, /\/api\/config/);
  assert.match(auth, /auth_mode === "supabase"/);
  assert.match(auth, /\/auth\/v1\/token\?grant_type=password/);
  assert.match(auth, /\/auth\/v1\/signup/);
  assert.match(auth, /apikey/);
  assert.match(auth, /supabase_anon_key/);
  assert.match(auth, /\/api\/auth\/login/);
  assert.match(auth, /\/api\/auth\/signup/);
  assert.match(auth, /Check your email to confirm your account/);
  assert.doesNotMatch(login, /#22c55e|#16a34a|#10b981|green/i);
});

test("supabase sign-in posts email and password with the anon apikey", async () => {
  const { signInWithPassword } = await loadTsModule("src/auth.ts", "auth-signin");
  const calls = [];
  globalThis.fetch = async (url, init = {}) => {
    calls.push({ url: String(url), init });
    return {
      ok: true,
      json: async () => ({ access_token: "supabase-access-token" }),
    };
  };
  const result = await signInWithPassword(
    {
      auth_mode: "supabase",
      supabase_url: "https://example.supabase.co/",
      supabase_anon_key: "anon-key",
    },
    "member@example.com",
    "password-12",
  );
  assert.equal(result.token, "supabase-access-token");
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "https://example.supabase.co/auth/v1/token?grant_type=password");
  assert.equal(calls[0].init.headers.apikey, "anon-key");
  assert.deepEqual(JSON.parse(calls[0].init.body), {
    email: "member@example.com",
    password: "password-12",
  });
});

test("supabase sign-up reports email confirmation when no session is returned", async () => {
  const { signUpWithPassword } = await loadTsModule("src/auth.ts", "auth-signup");
  globalThis.fetch = async () => ({
    ok: true,
    json: async () => ({ id: "user-1", email: "member@example.com", confirmation_sent_at: "2026-12-29T00:00:00Z" }),
  });
  const result = await signUpWithPassword(
    {
      auth_mode: "supabase",
      supabase_url: "https://example.supabase.co",
      supabase_anon_key: "anon-key",
    },
    "member@example.com",
    "password-12",
    "Member Name",
  );
  assert.equal(result.needsConfirmation, true);
  assert.match(result.message, /confirm your account/i);
  assert.equal(result.token, undefined);
});

test("network failures surface a clear sign-in error", async () => {
  const { signInWithPassword } = await loadTsModule("src/auth.ts", "auth-network");
  globalThis.fetch = async () => {
    throw new TypeError("Failed to fetch");
  };
  await assert.rejects(
    () => signInWithPassword(
      {
        auth_mode: "supabase",
        supabase_url: "https://example.supabase.co",
        supabase_anon_key: "anon-key",
      },
      "member@example.com",
      "password-12",
    ),
    /Could not reach the sign-in service/,
  );
});

test("dev auth mode still posts to DealFlow login and signup endpoints", async () => {
  const { signInWithPassword, signUpWithPassword } = await loadTsModule("src/auth.ts", "auth-dev");
  const calls = [];
  globalThis.fetch = async (url, init = {}) => {
    calls.push({ url: String(url), init });
    return {
      ok: true,
      json: async () => ({ token: "dev-token" }),
    };
  };
  const login = await signInWithPassword({ auth_mode: "dev" }, "demo@dealflow.app", "demo-password-1");
  const signup = await signUpWithPassword({ auth_mode: "dev" }, "new@example.com", "password-12", "New Member");
  assert.equal(login.token, "dev-token");
  assert.equal(signup.token, "dev-token");
  assert.equal(calls[0].url, "/api/auth/login");
  assert.equal(calls[1].url, "/api/auth/signup");
});
