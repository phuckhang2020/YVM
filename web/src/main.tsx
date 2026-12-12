import { StrictMode, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router";
import { Spinner } from "./components/ui";
import "./index.css";
import AddVideos from "./pages/admin/AddVideos";
import AdminLayout from "./pages/admin/AdminLayout";
import Categories from "./pages/admin/Categories";
import Dashboard from "./pages/admin/Dashboard";
import Downloads from "./pages/admin/Downloads";
import Library from "./pages/admin/Library";
import Profiles from "./pages/admin/Profiles";
import Settings from "./pages/admin/Settings";
import Home from "./pages/Home";
import { CategoryPage, HistoryPage, PlaylistPage, SearchPage } from "./pages/Lists";
import Channels from "./pages/admin/Channels";
import Playlists from "./pages/admin/Playlists";
import ProfilePicker from "./pages/ProfilePicker";
import Watch from "./pages/Watch";
import { I18nProvider } from "./i18n";
import { SessionProvider, useSession } from "./session";

function RequireProfile({ children }: { children: ReactNode }) {
  const { me, loading } = useSession();
  if (loading) return <Spinner className="pt-32" />;
  if (!me) return <Navigate to="/profiles" replace />;
  return <>{children}</>;
}

function App() {
  return (
    <Routes>
      <Route path="/profiles" element={<ProfilePicker />} />
      <Route path="/admin" element={<AdminLayout />}>
        <Route index element={<Dashboard />} />
        <Route path="add" element={<AddVideos />} />
        <Route path="downloads" element={<Downloads />} />
        <Route path="library" element={<Library />} />
        <Route path="categories" element={<Categories />} />
        <Route path="profiles" element={<Profiles />} />
        <Route path="playlists" element={<Playlists />} />
        <Route path="channels" element={<Channels />} />
        <Route path="settings" element={<Settings />} />
      </Route>
      <Route path="/" element={<RequireProfile><Home /></RequireProfile>} />
      <Route path="/c/:id" element={<RequireProfile><CategoryPage /></RequireProfile>} />
      <Route path="/search" element={<RequireProfile><SearchPage /></RequireProfile>} />
      <Route path="/history" element={<RequireProfile><HistoryPage /></RequireProfile>} />
      <Route path="/playlist/:id" element={<RequireProfile><PlaylistPage /></RequireProfile>} />
      <Route path="/watch/:id" element={<RequireProfile><Watch /></RequireProfile>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <I18nProvider>
      <BrowserRouter>
        <SessionProvider>
          <App />
        </SessionProvider>
      </BrowserRouter>
    </I18nProvider>
  </StrictMode>,
);
