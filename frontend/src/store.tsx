// Session context: app config, current user, profile, module flags.
import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getToken, setToken } from "./api";

export interface ModuleFlags {
  label?: string;
  tier?: string;
  modules?: string[];
  pillars?: Record<string, { label: string; description: string; modules: string[] }>;
  pillar_order?: string[];
  pipeline_stages?: string[];
  stage_labels?: Record<string, string>;
  dashboard_widgets?: string[];
  vocabulary?: Record<string, string>;
  capital_tracking?: boolean;
}

interface Session {
  config: any;
  user: any;
  org: any;
  profile: any;
  flags: ModuleFlags;
  onboarded: boolean;
  loading: boolean;
  refresh: () => Promise<void>;
  logout: () => void;
  toast: (msg: string) => void;
}

const Ctx = createContext<Session>(null as any);
export const useSession = () => useContext(Ctx);

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [config, setConfig] = useState<any>({});
  const [me, setMe] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!getToken()) {
      setMe(null);
      setLoading(false);
      return;
    }
    try {
      const data = await api.get("/api/auth/me");
      setMe(data);
    } catch {
      setToken(null);
      setMe(null);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    api.get("/api/config").then(setConfig).catch(() => {});
    refresh();
  }, [refresh]);

  const toast = useCallback((msg: string) => {
    setToastMsg(msg);
    window.setTimeout(() => setToastMsg(null), 3200);
  }, []);

  const value: Session = {
    config,
    user: me?.user || null,
    org: me?.org || null,
    profile: me?.profile || null,
    flags: (me?.profile?.module_flags as ModuleFlags) || {},
    onboarded: !!me?.onboarded,
    loading,
    refresh,
    logout: () => {
      setToken(null);
      setMe(null);
    },
    toast,
  };

  return (
    <Ctx.Provider value={value}>
      {children}
      {toastMsg && <div className="toast">{toastMsg}</div>}
    </Ctx.Provider>
  );
}
