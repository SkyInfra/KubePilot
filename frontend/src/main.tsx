import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  Activity,
  ArrowUpRight,
  BookOpen,
  ChartNoAxesCombined,
  Command as CommandIcon,
  Crosshair,
  FlaskConical,
  GitFork,
  LayoutDashboard,
  Menu,
  Network,
  RefreshCw,
  ScanLine,
  ShieldCheck,
  Sparkles,
  TriangleAlert,
  X,
} from "lucide-react";
import { api, clock, type Snapshot } from "./api";
import { Command, Topology } from "./monitor";
import { Incidents, KnowledgeBase, OptimizationLab, SearchLab } from "./labs";
import { ControlsPage, Diagnostics, Reports } from "./operations";
import { Badge, Button, Card, Empty, Skeleton } from "./ui";
import "./style.css";

const pages = [
  {
    id: "command",
    title: "Command Center",
    description:
      "Monitor cluster health, service dependencies, and recovery activity.",
    icon: LayoutDashboard,
    group: "Operations",
  },
  {
    id: "topology",
    title: "Infrastructure Topology",
    description:
      "Inspect live workloads and trace outage impact across service dependencies.",
    icon: Network,
    group: "Operations",
  },
  {
    id: "incidents",
    title: "Incident Analysis",
    description:
      "Review infrastructure findings, evidence, and root cause hypotheses.",
    icon: TriangleAlert,
    group: "Operations",
  },
  {
    id: "recovery",
    title: "Autonomous Recovery",
    description: "Validate, approve, and verify bounded lab recovery actions.",
    icon: ShieldCheck,
    group: "Operations",
  },
  {
    id: "algorithms",
    title: "AI Algorithm Laboratory",
    description: "Run classical search over a dependency-aware recovery model.",
    icon: GitFork,
    group: "Intelligence",
  },
  {
    id: "optimization",
    title: "Resource Optimization",
    description:
      "Compare optimization strategies under placement and capacity constraints.",
    icon: Sparkles,
    group: "Intelligence",
  },
  {
    id: "knowledge",
    title: "Knowledge Base",
    description:
      "Inspect infrastructure facts, Prolog queries, and expert system inferences.",
    icon: BookOpen,
    group: "Intelligence",
  },
  {
    id: "diagnostics",
    title: "Visual Diagnostics",
    description: "Extract and verify infrastructure evidence from screenshots.",
    icon: ScanLine,
    group: "Intelligence",
  },
  {
    id: "chaos",
    title: "Chaos Engineering",
    description:
      "Run reversible failure experiments on dedicated lab workloads.",
    icon: FlaskConical,
    group: "Experiments",
  },
  {
    id: "reports",
    title: "Performance Reports",
    description:
      "Review measured experiments, infrastructure history, and incident timelines.",
    icon: ChartNoAxesCombined,
    group: "Experiments",
  },
];
const getRoute = () =>
  pages.find((page) => page.id === location.hash.slice(1)) ?? pages[0];
const client = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, staleTime: 2000, refetchOnWindowFocus: false },
  },
});

function App() {
  const [page, setPage] = useState(getRoute);
  const [menu, setMenu] = useState(false);
  const [stream, setStream] = useState(false);
  const cache = useQueryClient();
  const query = useQuery({
    queryKey: ["snapshot"],
    queryFn: () => api<Snapshot>("snapshot"),
    refetchInterval: stream ? false : 5000,
  });
  useEffect(() => {
    const change = () => {
      setPage(getRoute());
      setMenu(false);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    let socket: WebSocket | undefined,
      timer: ReturnType<typeof setTimeout> | undefined;
    let shutdown = false;
    const connect = () => {
      socket = new WebSocket(
        `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/events`,
      );
      socket.onopen = () => setStream(true);
      socket.onmessage = (event) => {
        try {
          cache.setQueryData<Snapshot>(["snapshot"], JSON.parse(event.data));
        } catch {
          socket?.close();
        }
      };
      socket.onclose = () => {
        if (shutdown) return;
        setStream(false);
        timer = setTimeout(connect, 2500);
      };
    };
    connect();
    return () => {
      shutdown = true;
      clearTimeout(timer);
      socket?.close();
    };
  }, [cache]);
  const data = query.data;
  const connected = data?.connection === "live";
  const title = page.title;

  const screens = {
    command: data && <Command data={data} />,
    topology: data && (
      <Card
        title="Service dependency graph"
        description="Select a workload to inspect its status or replay impact traversal."
      >
        <Topology workloads={data.workloads} />
      </Card>
    ),
    incidents: data && <Incidents data={data} />,
    recovery: data && <ControlsPage key="recovery" chaos={false} data={data} />,
    algorithms: <SearchLab />,
    optimization: <OptimizationLab />,
    knowledge: <KnowledgeBase />,
    diagnostics: <Diagnostics />,
    chaos: data && <ControlsPage key="chaos" chaos data={data} />,
    reports: <Reports />,
  };
  return (
    <div className="app">
      <a
        className="skip"
        href="#main-content"
        onClick={(event) => {
          event.preventDefault();
          const target = document.getElementById("main-content");
          target?.focus();
          target?.scrollIntoView();
        }}
      >
        Skip navigation
      </a>
      {menu && (
        <button
          className="scrim"
          aria-label="Close navigation"
          onClick={() => setMenu(false)}
        />
      )}
      <aside className={`sidebar ${menu ? "open" : ""}`}>
        <a href="#command" className="brand">
          <img src="/kubepilot.svg" width="36" height="36" alt="" />
          <span>
            <strong>KubePilot</strong>
            <small>Infrastructure operations</small>
          </span>
        </a>
        <div className="workspace">
          <span className="workspace-icon">
            <CommandIcon size={17} />
          </span>
          <span>
            <strong>Local Kubernetes</strong>
            <small>kubepilot-lab</small>
          </span>
        </div>
        <nav aria-label="Dashboard screens">
          {["Operations", "Intelligence", "Experiments"].map((group) => (
            <div key={group} className="nav-group">
              <span className="nav-label">{group}</span>
              {pages
                .filter((item) => item.group === group)
                .map((item) => (
                  <a
                    href={`#${item.id}`}
                    key={item.id}
                    aria-current={page.id === item.id ? "page" : undefined}
                  >
                    <item.icon size={17} />
                    <span>{item.title}</span>
                  </a>
                ))}
            </div>
          ))}
        </nav>
        <div className="sidebar-foot">
          <Activity size={16} />
          <span>
            <strong>
              {stream ? "Live update stream" : "Polling for updates"}
            </strong>
            <small>
              {connected ? "Kubernetes connected" : "Cluster disconnected"}
            </small>
          </span>
          <i className={connected ? "online" : ""} />
        </div>
      </aside>
      <div className="shell">
        <header className="topbar">
          <div className="breadcrumb">
            <Button
              className="menu-toggle"
              aria-label={menu ? "Close navigation" : "Open navigation"}
              aria-expanded={menu}
              onClick={() => setMenu(!menu)}
            >
              {menu ? <X size={20} /> : <Menu size={20} />}
            </Button>
            <Crosshair size={15} />
            <span>Workspace</span>
            <span className="separator">/</span>
            <strong>{title}</strong>
          </div>
          <div className="top-tools">
            <Badge tone={connected ? "healthy" : "info"}>
              {connected ? "Lab connected" : "Lab offline"}
            </Badge>
            <span className="top-divider" />
            <span className="environment">LOCAL</span>
          </div>
        </header>
        <main id="main-content" className="content" tabIndex={-1}>
          <div className="page-head">
            <div>
              <div className="page-context">
                <span /> {page.group} <span className="context-divider">/</span>{" "}
                kubepilot-lab
              </div>
              <h1>{title}</h1>
              <p>{page.description}</p>
            </div>
            <div className="page-actions">
              {data && <time dateTime={data.at}>Updated {clock(data.at)}</time>}
              <Button
                onClick={() => void query.refetch()}
                disabled={query.isFetching}
                aria-label="Refresh cluster snapshot"
              >
                <RefreshCw size={15} />
                <span>Refresh</span>
              </Button>
              {page.id === "command" && (
                <a href="#topology" className="button primary">
                  <Network size={16} />
                  View topology
                  <ArrowUpRight size={13} />
                </a>
              )}
            </div>
          </div>
          {query.isLoading && !data && (
            <div className="card loading">
              <img src="/kubepilot.svg" alt="KubePilot" />
              <Skeleton />
            </div>
          )}
          {query.error && !data && (
            <Empty
              title="Backend unavailable"
              text={query.error.message}
              error
            />
          )}
          <div className="screen" key={page.id}>
            {screens[page.id as keyof typeof screens]}
          </div>
        </main>
      </div>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>
  </StrictMode>,
);
