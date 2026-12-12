import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router";
import { AUTH_EXPIRED_EVENT, tokens } from "../../api/client";
import { AdminLoginDialog } from "../../components/AdminButton";
import { BackIcon, ShieldIcon } from "../../components/Icons";
import { ToastProvider } from "./kit";
import { useI18n, type MessageKey } from "../../i18n";

const NAV: { to: string; label: MessageKey; end?: boolean }[] = [
  { to: "/admin", label: "admin.overview", end: true },
  { to: "/admin/add", label: "admin.addVideo" },
  { to: "/admin/downloads", label: "admin.downloads" },
  { to: "/admin/library", label: "admin.library" },
  { to: "/admin/categories", label: "admin.categories" },
  { to: "/admin/profiles", label: "admin.profiles" },
  { to: "/admin/playlists", label: "admin.playlists" },
  { to: "/admin/channels", label: "admin.channels" },
  { to: "/admin/settings", label: "admin.settings" },
];

/** Inside the iPhone app the admin pages run in a web view: no link back to the video pages. */
declare global {
  interface Window {
    webkit?: { messageHandlers?: { yvm?: { postMessage: (message: string) => void } } };
  }
}

function isEmbedded(): boolean {
  try {
    if (new URLSearchParams(window.location.search).get("embed") === "1") sessionStorage.setItem("yvm.embed", "1");
    return sessionStorage.getItem("yvm.embed") === "1";
  } catch {
    return false;
  }
}

function tellApp(message: "close" | "signedOut") {
  window.webkit?.messageHandlers?.yvm?.postMessage(message);
}

export default function AdminLayout() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [signedIn, setSignedIn] = useState(!!tokens.admin());
  const { pathname } = useLocation();
  const mobileNav = useRef<HTMLElement>(null);
  const [embedded] = useState(isEmbedded);

  // Keep the current tab visible in the scrolling tab bar on phones.
  useEffect(() => {
    mobileNav.current?.querySelector('[aria-current="page"]')?.scrollIntoView({ inline: "center", block: "nearest" });
  }, [pathname, signedIn]);

  useEffect(() => {
    const onExpired = (e: Event) => (e as CustomEvent).detail === "admin" && setSignedIn(false);
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  }, []);

  const signOut = () => {
    tokens.setAdmin(null);
    if (embedded) {
      tellApp("signedOut");
      return;
    }
    navigate("/");
  };

  const tab = ({ isActive }: { isActive: boolean }) =>
    `shrink-0 rounded-lg px-3 py-2 text-sm font-medium lg:w-full ${isActive ? "bg-surface-2 text-fg" : "text-muted hover:bg-surface hover:text-fg"}`;

  return (
    <ToastProvider>
      <div className="min-h-dvh">
        <header className="safe-top sticky top-0 z-30 border-b border-line bg-bg/95 backdrop-blur">
          <div className="flex h-14 items-center justify-between px-4 sm:px-6">
            {embedded ? (
              <button onClick={() => tellApp("close")} className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-fg">
                <BackIcon width={20} height={20} />
                {t("admin.close")}
              </button>
            ) : (
              <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-fg">
                <BackIcon width={20} height={20} />
                <span className="hidden sm:inline">{t("admin.backToVideos")}</span>
                <span className="sm:hidden">{t("admin.backShort")}</span>
              </Link>
            )}
            <span className="inline-flex items-center gap-2 font-semibold">
              <ShieldIcon width={20} height={20} /> {t("common.admin")}
            </span>
            {signedIn ? (
              <button onClick={signOut} className="text-sm font-medium text-muted hover:text-fg">
                {t("admin.signOut")}
              </button>
            ) : (
              <span className="w-10" />
            )}
          </div>
          {signedIn && (
            <nav ref={mobileNav} className="no-scrollbar flex gap-1 overflow-x-auto px-3 pb-2 lg:hidden" aria-label={t("admin.nav")}>
              {NAV.map((n) => (
                <NavLink key={n.to} to={n.to} end={n.end} className={tab}>
                  {t(n.label)}
                </NavLink>
              ))}
            </nav>
          )}
        </header>
        {signedIn ? (
          <div className="mx-auto flex max-w-6xl gap-8 px-4 py-6 sm:px-6">
            <nav className="hidden w-48 shrink-0 flex-col gap-1 lg:flex" aria-label={t("admin.nav")}>
              {NAV.map((n) => (
                <NavLink key={n.to} to={n.to} end={n.end} className={tab}>
                  {t(n.label)}
                </NavLink>
              ))}
            </nav>
            <main className="min-w-0 flex-1 pb-16">
              <Outlet />
            </main>
          </div>
        ) : (
          <AdminLoginDialog
            open
            onClose={() => (embedded ? tellApp("close") : navigate("/"))}
            onSuccess={() => setSignedIn(true)}
          />
        )}
      </div>
    </ToastProvider>
  );
}
