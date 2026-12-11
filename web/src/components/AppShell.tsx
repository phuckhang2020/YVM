import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate, useSearchParams } from "react-router";
import { useSession } from "../session";
import { AdminButton } from "./AdminButton";
import { BackIcon, FolderIcon, HistoryIcon, HomeIcon, SearchIcon } from "./Icons";
import { Avatar } from "./ui";
import { useI18n } from "../i18n";

export function Logo() {
  const { t } = useI18n();
  return (
    <Link to="/" className="flex items-center gap-1.5 font-bold tracking-tight" aria-label={t("common.yvmHome")}>
      <svg width="28" height="28" viewBox="0 0 64 64" aria-hidden>
        <rect width="64" height="64" rx="14" fill="#e5484d" />
        <path d="M25 14l7 7 7-7" fill="none" stroke="#fff" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
        <rect x="12" y="21" width="40" height="30" rx="7" fill="#fff" />
        <path d="M28 29v14l11-7z" fill="#e5484d" />
      </svg>
      <span className="text-lg">YVM</span>
    </Link>
  );
}

function SearchBox({ onDone }: { onDone?: () => void }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const { pathname } = useLocation();
  const [q, setQ] = useState(pathname === "/search" ? (params.get("q") ?? "") : "");

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const term = q.trim();
    if (!term) return;
    navigate(`/search?q=${encodeURIComponent(term)}`);
    onDone?.();
  };

  return (
    <form onSubmit={submit} role="search" className="flex w-full">
      <input
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder={t("common.searchVideo")}
        aria-label={t("common.searchVideo")}
        autoFocus={!!onDone}
        className="min-w-0 flex-1 rounded-l-full border border-line bg-bg px-4 py-2 outline-none focus:border-[#1c62b9]"
      />
      <button type="submit" aria-label={t("common.search")} className="rounded-r-full border border-l-0 border-line bg-surface-2 px-5 hover:bg-line">
        <SearchIcon width={20} height={20} />
      </button>
    </form>
  );
}

function ProfileMenu() {
  const { t } = useI18n();
  const { me, signOut } = useSession();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const close = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  if (!me) return null;
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen((o) => !o)} aria-label={t("shell.profileMenu", { name: me.name })} className="rounded-full">
        <Avatar id={me.id} name={me.name} avatar={me.avatar} size={34} />
      </button>
      {open && (
        <div className="absolute right-0 top-11 z-40 w-56 overflow-hidden rounded-xl bg-surface-2 py-2 shadow-2xl">
          <div className="flex items-center gap-3 px-4 py-2">
            <Avatar id={me.id} name={me.name} avatar={me.avatar} size={36} />
            <span className="truncate font-medium">{me.name}</span>
          </div>
          <div className="my-1 border-t border-line" />
          <button onClick={signOut} className="w-full px-4 py-2.5 text-left text-sm hover:bg-line">
            {t("shell.switchProfile")}
          </button>
        </div>
      )}
    </div>
  );
}

function SideNav() {
  const { t } = useI18n();
  const { categories } = useSession();
  const item = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-4 rounded-xl px-3 py-2.5 text-sm ${isActive ? "bg-surface-2 font-semibold" : "hover:bg-surface"}`;
  return (
    <nav className="hidden w-60 shrink-0 overflow-y-auto px-3 pb-6 lg:block" aria-label={t("common.categories")}>
      <NavLink to="/" end className={item}>
        <HomeIcon width={20} height={20} /> {t("common.home")}
      </NavLink>
      <NavLink to="/history" className={item}>
        <HistoryIcon width={20} height={20} /> {t("common.history")}
      </NavLink>
      <div className="my-3 border-t border-line" />
      <p className="px-3 pb-2 text-base font-semibold">{t("common.categories")}</p>
      {categories
        .filter((c) => c.video_count > 0)
        .map((c) => (
          <NavLink key={c.id} to={`/c/${c.id}`} className={item}>
            <FolderIcon width={20} height={20} style={{ color: c.color ?? undefined }} />
            <span className="truncate">{c.name}</span>
          </NavLink>
        ))}
    </nav>
  );
}

/** Category chips for phones and tablets (the sidebar is hidden there). */
export function CategoryChips({ activeId }: { activeId?: number }) {
  const { t } = useI18n();
  const { categories } = useSession();
  const chip = (active: boolean) =>
    `shrink-0 rounded-lg px-3 py-1.5 text-sm font-medium ${active ? "bg-fg text-bg" : "bg-surface-2 hover:bg-line"}`;
  return (
    <div className="no-scrollbar mb-5 flex gap-2 overflow-x-auto px-4 sm:px-6 lg:hidden">
      <Link to="/" className={chip(activeId === undefined)}>
        {t("common.all")}
      </Link>
      {categories
        .filter((c) => c.video_count > 0)
        .map((c) => (
          <Link key={c.id} to={`/c/${c.id}`} className={chip(c.id === activeId)}>
            {c.name}
          </Link>
        ))}
      <Link to="/history" className={chip(false)}>
        {t("common.history")}
      </Link>
    </div>
  );
}

export function AppShell({ children, sidebar = true }: { children: ReactNode; sidebar?: boolean }) {
  const { t } = useI18n();
  const [mobileSearch, setMobileSearch] = useState(false);
  return (
    <div className="min-h-dvh">
      <header className="safe-top sticky top-0 z-30 bg-bg/95 backdrop-blur">
        {mobileSearch ? (
          <div className="flex h-14 items-center gap-2 px-2">
            <button onClick={() => setMobileSearch(false)} className="rounded-full p-2 hover:bg-surface-2" aria-label={t("common.back")}>
              <BackIcon />
            </button>
            <SearchBox onDone={() => setMobileSearch(false)} />
          </div>
        ) : (
          <div className="flex h-14 items-center justify-between gap-4 px-4 sm:px-6">
            <Logo />
            <div className="hidden max-w-xl flex-1 sm:block">
              <SearchBox />
            </div>
            <div className="flex items-center gap-2 sm:gap-3">
              <button onClick={() => setMobileSearch(true)} className="rounded-full p-2 hover:bg-surface-2 sm:hidden" aria-label={t("common.search")}>
                <SearchIcon />
              </button>
              <span className="hidden sm:inline">
                <AdminButton />
              </span>
              <span className="sm:hidden">
                <AdminButton compact />
              </span>
              <ProfileMenu />
            </div>
          </div>
        )}
      </header>
      <div className="flex">
        {sidebar && <SideNav />}
        <main className="min-w-0 flex-1 pb-10 pt-3">{children}</main>
      </div>
    </div>
  );
}
