import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../services/api";

export function useOnlineStatus(): boolean {
  const [online, setOnline] = useState<boolean>(() => (typeof navigator !== "undefined" ? navigator.onLine : true));

  useEffect(() => {
    const handleOnline = () => setOnline(true);
    const handleOffline = () => setOnline(false);
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, []);

  return online;
}

export function useSystemStatus() {
  const browserOnline = useOnlineStatus();

  const healthQuery = useQuery({
    queryKey: ["system-health"],
    queryFn: api.getHealth,
    refetchInterval: 30000,
    retry: 1,
  });

  const aiQuery = useQuery({
    queryKey: ["ai-status"],
    queryFn: api.getAIStatus,
    refetchInterval: 30000,
    retry: 1,
  });

  const backendReachable = healthQuery.isSuccess && healthQuery.data?.database_ready;
  const activeMode = aiQuery.data?.active_primary_mode ?? "deterministic";

  return {
    browserOnline,
    backendReachable,
    backendChecking: healthQuery.isLoading,
    activeMode,
    aiStatus: aiQuery.data,
  };
}
