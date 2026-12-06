import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  Outlet,
  Link,
  createRootRouteWithContext,
  useRouter,
  HeadContent,
  Scripts,
  ClientOnly,
  useLocation,
  useNavigate,
  type ErrorComponentProps,
} from "@tanstack/react-router";
import { useEffect, type ReactNode } from "react";

import { Footer, pill } from "@/components/site/ui";
import { Button } from '@/components/ui/button';
import { SCOPE_KEYS, parseScope, type ScopeKey } from '@/lib/results';
import { resolveArea } from '@/lib/area';
import appCss from "../styles.css?url";
import { reportLovableError } from "../lib/lovable-error-reporting";

function NotFoundComponent() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4">
      <div className="max-w-md text-center">
        <h1 className="text-7xl font-bold text-foreground">404</h1>
        <h2 className="mt-4 text-xl font-semibold text-foreground">Page not found</h2>
        <p className="mt-2 text-sm text-muted-foreground">
          The page you're looking for doesn't exist or has been moved.
        </p>
        <div className="mt-6">
          <Link
            to="/"
            search={{ gebiet: 'kreis4' }}
            className="inline-flex items-center justify-center rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90"
          >
            Go home
          </Link>
        </div>
      </div>
    </div>
  );
}

function ErrorComponent({ error, reset }: ErrorComponentProps) {
  console.error(error);
  const router = useRouter();
  useEffect(() => {
    reportLovableError(error, { boundary: "tanstack_root_error_component" });
  }, [error]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4">
      <div className="max-w-md text-center">
        <h1 className="text-xl font-semibold tracking-tight text-foreground">
          This page didn't load
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Something went wrong on our end. You can try refreshing or head back home.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          <button
            onClick={() => {
              router.invalidate();
              reset();
            }}
            className="inline-flex items-center justify-center rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90"
          >
            Try again
          </button>
          <a
            href="/"
            className="inline-flex items-center justify-center rounded-md border border-input bg-background px-4 py-2 text-sm font-medium text-foreground transition-colors hover:bg-accent"
          >
            Go home
          </a>
        </div>
      </div>
    </div>
  );
}

export const Route = createRootRouteWithContext<{ queryClient: QueryClient }>()({
  validateSearch: (s: Record<string, unknown>): { gebiet?: ScopeKey } => s['gebiet'] === undefined ? {} : { gebiet: parseScope(s['gebiet']) },
  head: () => ({
    // Replace these placeholders with the app's name and description when first building the app.
    // Each content route, / included, must still set its own head(). Never add og:image or
    // twitter:image here: every page without its own would inherit the root's preview image.
    meta: [
      { charSet: "utf-8" },
      { name: "viewport", content: "width=device-width, initial-scale=1" },
      { title: "Truck vs CST · District 4 delivery race" },
      { name: "description", content: "Live simulation: today’s truck versus Cargo sous terrain delivering to 21 shops in Zürich District 4." },
      { name: "author", content: "Lovable" },
      { property: "og:title", content: "Truck vs CST · District 4 delivery race" },
      { property: "og:description", content: "Live simulation: truck versus Cargo sous terrain in Zürich District 4." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
      { name: "twitter:site", content: "@Lovable" },
    ],
    links: [
      {
        rel: "stylesheet",
        href: appCss,
      },
      { rel: "preconnect", href: "https://fonts.googleapis.com" },
      { rel: "preconnect", href: "https://fonts.gstatic.com", crossOrigin: "anonymous" },
      { rel: "stylesheet", href: "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap" },
      { rel: "icon", href: "/favicon.ico", type: "image/x-icon" },
    ],
  }),
  shellComponent: RootShell,
  component: RootComponent,
  notFoundComponent: NotFoundComponent,
  errorComponent: ErrorComponent,
});

function RootShell({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <head>
        <HeadContent />
      </head>
      <body>
        {children}
        <Scripts />
      </body>
    </html>
  );
}

function RootComponent() {
  const { queryClient } = Route.useRouteContext();
  const { gebiet } = Route.useSearch();

  return (
    <QueryClientProvider client={queryClient}>
      {/* Required: nested routes render here. Removing <Outlet /> breaks all child routes. */}
      <div className="min-h-screen bg-background text-foreground">
        <TopBar />
        {gebiet ? <Outlet /> : <ClientOnly fallback={<div className="min-h-[60vh]" />}><Outlet /></ClientOnly>}
        <Footer />
      </div>
    </QueryClientProvider>
  );
}

const TABS = [
  ["/", "Overview"], ["/kosten", "Costs"], ["/hub", "Hub location"], ["/betrieb", "Operations & benefit"], ["/routen", "Route planner"],
  ["/szenarien", "Scenarios"], ["/grossverteiler", "Retail chains"], ["/demo", "Demo"],
] as const;

function TopBar() {
  const { gebiet = 'kreis4' } = Route.useSearch();
  const location = useLocation();
  const navigate = useNavigate();
  const target = TABS.find(([path]) => path === location.pathname)?.[0] ?? '/';
  const disabled = location.pathname === '/' || location.pathname === '/grossverteiler';
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    try {
      if (!params.has('gebiet')) {
        const saved = resolveArea(undefined, localStorage.getItem('cst-gebiet'));
        const timer = window.setTimeout(() => { void navigate({ to: target, search: { gebiet: saved }, replace: true }); }, 0);
        return () => window.clearTimeout(timer);
      } else localStorage.setItem('cst-gebiet', gebiet);
    } catch { /* Storage can be unavailable; the URL remains authoritative. */ }
    return undefined;
  }, [location.searchStr, gebiet, navigate, target]);
  return (
    <nav className="flex flex-wrap items-center gap-3 border-b px-6 py-3 lg:px-10">
      <Link to="/" search={{ gebiet }} className="shrink-0 text-sm font-semibold">Zürich last-mile analysis</Link>
      <div className="ml-auto min-w-0 overflow-x-auto">
        <div className="flex w-max rounded-md border p-0.5">
          {TABS.map(([to, label]) => (
            <Link key={to} to={to} search={{ gebiet }} className={pill} activeOptions={{ exact: to === "/" }}>{label}</Link>
          ))}
        </div>
      </div>
      <div className="flex w-full justify-end xl:w-auto" title={disabled ? 'applies to all of Zürich' : undefined}>
        <div className="flex rounded-md border p-0.5" role="group" aria-label="Global area">
          {SCOPE_KEYS.map(k => <Button key={k} variant="ghost" size="sm" disabled={disabled} aria-pressed={k === (disabled ? 'zuerich' : gebiet)} onClick={() => void navigate({ to: target, search: { gebiet: k } })} className={k === (disabled ? 'zuerich' : gebiet) ? 'bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground' : 'text-muted-foreground'}>{k === 'zuerich' ? 'All of Zürich' : k === 'kreis4' ? 'District 4' : 'District 7'}</Button>)}
        </div>
      </div>
    </nav>
  );
}
