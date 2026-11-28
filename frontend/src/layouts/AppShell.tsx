import { useEffect, useState, type ReactNode } from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  Bot,
  CalendarClock,
  Cpu,
  Home,
  LayoutDashboard,
  Leaf,
  Menu,
  Server,
  Settings,
  TrainFront,
  Users,
  Wifi,
  WifiOff,
  Wind,
  X,
} from "lucide-react";
import { useSystemStatus } from "../hooks/useSystemStatus";

const NAV_ITEMS = [
  { to: "/", label: "Overview", Icon: LayoutDashboard },
  { to: "/air-quality", label: "Air Quality", Icon: Wind },
  { to: "/planner", label: "Daily Planner", Icon: CalendarClock },
  { to: "/indoor", label: "Indoor Air", Icon: Home },
  { to: "/mobility", label: "Smart Mobility", Icon: TrainFront },
  { to: "/impact", label: "My Impact", Icon: Activity },
  { to: "/community", label: "Community", Icon: Users },
  { to: "/assistant", label: "AI Assistant", Icon: Bot },
  { to: "/settings", label: "Settings", Icon: Settings },
];

export function AppShell({ children }: { children: ReactNode }) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const { browserOnline, backendReachable, backendChecking, activeMode } = useSystemStatus();

  useEffect(() => {
    if (!mobileNavOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMobileNavOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileNavOpen]);

  const modeLabel =
    activeMode === "gemini"
      ? "AI Mode: Gemini"
      : activeMode === "cloudflare"
        ? "AI Mode: Cloudflare Backup"
        : "AI Mode: Deterministic Local";

  return (
    <div className="min-h-screen bg-[#f6f7f4] text-[#13221a]">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <header className="sticky top-0 z-30 border-b border-[#d5dfd7] bg-white/95 backdrop-blur-xs">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileNavOpen((prev) => !prev)}
              className="inline-flex items-center justify-center rounded-lg border border-[#d5dfd7] p-2 text-[#14452f] lg:hidden"
              aria-label={mobileNavOpen ? "Close navigation menu" : "Open navigation menu"}
              aria-expanded={mobileNavOpen}
              aria-controls="primary-navigation"
            >
              {mobileNavOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <NavLink to="/" className="flex items-center gap-2.5">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#14452f] text-white">
                <Leaf className="h-5 w-5 text-[#14b8a6]" aria-hidden="true" />
              </span>
              <div>
                <span className="block text-base font-bold tracking-tight text-[#14452f]">HawaSaathi</span>
                <span className="block text-[11px] font-medium text-[#43574c]">
                  Winter Smog & Community Protection
                </span>
              </div>
            </NavLink>
          </div>

          <div
            className="flex flex-wrap items-center gap-2 text-xs"
            role="status"
            aria-label="Independent connectivity, backend, and AI intelligence status"
          >
            <span
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 font-medium ${
                browserOnline
                  ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                  : "border-rose-300 bg-rose-50 text-rose-900"
              }`}
            >
              {browserOnline ? <Wifi className="h-3.5 w-3.5" aria-hidden="true" /> : <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />}
              <span>{browserOnline ? "Browser Online" : "Browser Offline"}</span>
            </span>

            <span
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 font-medium ${
                backendReachable
                  ? "border-teal-300 bg-teal-50 text-teal-900"
                  : backendChecking
                    ? "border-slate-300 bg-slate-100 text-slate-800"
                    : "border-amber-300 bg-amber-50 text-amber-950"
              }`}
            >
              <Server className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{backendReachable ? "Backend Connected" : backendChecking ? "Checking API..." : "Backend Unavailable"}</span>
            </span>

            <span className="inline-flex items-center gap-1 rounded-full border border-[#d5dfd7] bg-[#edf1ec] px-2.5 py-1 font-semibold text-[#14452f]">
              <Cpu className="h-3.5 w-3.5 text-[#0d7a72]" aria-hidden="true" />
              <span>{modeLabel}</span>
            </span>
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-7xl gap-6 px-4 py-6 sm:px-6">
        {mobileNavOpen && (
          <div
            aria-hidden="true"
            onClick={() => setMobileNavOpen(false)}
            className="fixed inset-0 z-30 bg-black/25 lg:hidden"
          />
        )}
        <aside
          id="primary-navigation"
          aria-label="Primary Navigation"
          className={`${
            mobileNavOpen ? "fixed inset-y-0 left-0 z-40 w-64 bg-white p-4 shadow-xl" : "hidden"
          } lg:static lg:block lg:w-56 lg:shrink-0 lg:bg-transparent lg:p-0 lg:shadow-none`}
        >
          <nav className="sticky top-20 space-y-1">
            {NAV_ITEMS.map(({ to, label, Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                onClick={() => setMobileNavOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-[#14452f] text-white shadow-xs"
                      : "text-[#293c31] hover:bg-[#e7f6f4] hover:text-[#14452f]"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
        </aside>

        <main id="main-content" tabIndex={-1} className="min-w-0 flex-1 space-y-6">
          {children}
        </main>
      </div>
    </div>
  );
}
