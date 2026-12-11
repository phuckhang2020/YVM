import { StrictMode, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router";
import { Spinner } from "./components/ui";
import "./index.css";
import Admin from "./pages/Admin";
import Home from "./pages/Home";
import { CategoryPage, HistoryPage, SearchPage } from "./pages/Lists";
import ProfilePicker from "./pages/ProfilePicker";
import Watch from "./pages/Watch";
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
      <Route path="/admin/*" element={<Admin />} />
      <Route path="/" element={<RequireProfile><Home /></RequireProfile>} />
      <Route path="/c/:id" element={<RequireProfile><CategoryPage /></RequireProfile>} />
      <Route path="/search" element={<RequireProfile><SearchPage /></RequireProfile>} />
      <Route path="/history" element={<RequireProfile><HistoryPage /></RequireProfile>} />
      <Route path="/watch/:id" element={<RequireProfile><Watch /></RequireProfile>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <SessionProvider>
        <App />
      </SessionProvider>
    </BrowserRouter>
  </StrictMode>,
);
