import { Suspense, lazy } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AppErrorBoundary } from "./components/AppErrorBoundary";
import { AppShell } from "./layouts/AppShell";

const OverviewPage = lazy(() => import("./pages/OverviewPage"));
const AirQualityPage = lazy(() => import("./pages/AirQualityPage"));
const PlannerPage = lazy(() => import("./pages/PlannerPage"));
const IndoorAirPage = lazy(() => import("./pages/IndoorAirPage"));
const MobilityPage = lazy(() => import("./pages/MobilityPage"));
const ImpactPage = lazy(() => import("./pages/ImpactPage"));
const CommunityPage = lazy(() => import("./pages/CommunityPage"));
const AssistantPage = lazy(() => import("./pages/AssistantPage"));
const SettingsPage = lazy(() => import("./pages/SettingsPage"));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      refetchOnWindowFocus: false,
    },
  },
});

export function AppRoutes() {
  return (
    <AppShell>
      <AppErrorBoundary>
        <Suspense
          fallback={
            <div className="rounded-xl border border-[#d5dfd7] bg-white p-6 text-sm text-[#43574c]" role="status">
              Loading module...
            </div>
          }
        >
          <Routes>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/air-quality" element={<AirQualityPage />} />
            <Route path="/planner" element={<PlannerPage />} />
            <Route path="/indoor" element={<IndoorAirPage />} />
            <Route path="/mobility" element={<MobilityPage />} />
            <Route path="/impact" element={<ImpactPage />} />
            <Route path="/community" element={<CommunityPage />} />
            <Route path="/assistant" element={<AssistantPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Routes>
        </Suspense>
      </AppErrorBoundary>
    </AppShell>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
