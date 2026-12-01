import { useCallback, useEffect, useState } from "react";
import {
  AudioLines,
  ChevronRight,
  RefreshCw,
  Bell,
  LogOut,
  Sparkles,
  ShieldCheck,
} from "lucide-react";
import { api, ApiError, post, type Dashboard } from "./api";
import { navigation, type Page } from "./navigation";
import { Label, Empty } from "./components/ui";
import { Login } from "./pages/Login";
import { Overview } from "./pages/Overview";
import { JobPage } from "./pages/JobPage";
import { Connections } from "./pages/Connections";
import { Voice } from "./pages/Voice";
export function App() {
  const [page, setPage] = useState<Page>(
    navigation.some((n) => n.path === location.pathname)
      ? (location.pathname as Page)
      : "/",
  );
  const [data, setData] = useState<Dashboard | null>(null);
  const [signedOut, setSignedOut] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  const reload = useCallback(() => setRevision((n) => n + 1), []);
  const navigate = (next: Page) => {
    history.pushState({}, "", next);
    setPage(next);
    window.scrollTo(0, 0);
  };
  useEffect(() => {
    const listener = () => setPage(location.pathname as Page);
    window.addEventListener("popstate", listener);
    return () => window.removeEventListener("popstate", listener);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    setError("");
    api<Dashboard>("/dashboard", { signal: controller.signal })
      .then((value) => {
        setData(value);
        setSignedOut(false);
      })
      .catch((e) => {
        if (e.name === "AbortError") return;
        if (e instanceof ApiError && e.status === 401) {
          setSignedOut(true);
          setData(null);
        } else setError(e.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [revision]);
  useEffect(() => {
    const timer = setInterval(reload, 60_000);
    return () => clearInterval(timer);
  }, [reload]);
  if (signedOut) return <Login onSuccess={reload} />;
  return (
    <div className="workspace">
      <aside className="sidebar">
        <a
          className="brand"
          href="/"
          onClick={(e) => {
            e.preventDefault();
            navigate("/");
          }}
        >
          <span className="brand-mark">
            <AudioLines />
          </span>
          ayllin<span className="brand-dot">.</span>
        </a>
        <Label>YOUR WORKSPACE</Label>
        <nav aria-label="Main navigation">
          {navigation.map(({ path, label, icon: Icon }) => (
            <a
              key={path}
              href={path}
              className={page === path ? "active" : ""}
              aria-current={page === path ? "page" : undefined}
              onClick={(e) => {
                e.preventDefault();
                navigate(path);
              }}
            >
              <Icon size={19} />
              {label}
              {path === "/job-emails" && data && (
                <span className="nav-count">{data.job_groups}</span>
              )}
            </a>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-note">
            <Sparkles size={19} />
            <strong>
              Less noise.
              <br />
              More possibility.
            </strong>
            <p>Space for your next good move.</p>
          </div>
          <div className="profile-icon">A</div>
          <div>
            <strong>Personal workspace</strong>
            <small>America/Chicago</small>
          </div>
          <button
            aria-label="Sign out"
            className="icon-button"
            onClick={async () => {
              try {
                await post("/logout");
                setData(null);
                setSignedOut(true);
              } catch (e) {
                setError((e as Error).message);
              }
            }}
          >
            <LogOut size={17} />
          </button>
        </div>
      </aside>
      <div className="workspace-main">
        <header className="topbar">
          <span>
            Workspace <ChevronRight size={14} />{" "}
            <strong>
              {navigation.find((n) => n.path === page)?.label || "Overview"}
            </strong>
          </span>
          <div>
            <span className="today">
              {new Intl.DateTimeFormat("en-US", {
                month: "long",
                day: "numeric",
                year: "numeric",
                timeZone: "America/Chicago",
              }).format(new Date())}
            </span>
            <button
              className="icon-button"
              aria-label="Refresh workspace"
              onClick={reload}
            >
              <RefreshCw size={17} />
            </button>
            <button
              className="icon-button notification-button"
              aria-label="View notifications"
              onClick={() => navigate("/connections")}
            >
              <Bell size={19} />
              {data?.notifications.recent.some(
                (n) => n.discord_state === "failed",
              ) && <i />}
            </button>
          </div>
        </header>
        <main id="main-content">
          {error && (
            <div className="error" role="alert">
              {error} <button onClick={reload}>Try again</button>
            </div>
          )}
          {loading && !data ? (
            <div className="loading" role="status">
              Getting your workspace ready…
            </div>
          ) : data ? (
            <>
              {page === "/" && <Overview data={data} navigate={navigate} />}{" "}
              {page === "/job-emails" && (
                <JobPage onUnauthorized={() => setSignedOut(true)} />
              )}{" "}
              {page === "/connections" && (
                <Connections data={data} reload={reload} />
              )}{" "}
              {page === "/voice" && <Voice />}
            </>
          ) : (
            !error && (
              <Empty>
                Your workspace is unavailable. Refresh to try again.
              </Empty>
            )
          )}
          <footer>
            <span>
              <ShieldCheck size={14} />
              Private by design · Read-only account imports
            </span>
            <span>Ayllin workspace · Central Time</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
