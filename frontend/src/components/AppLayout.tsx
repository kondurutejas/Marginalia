/** App shell layout with sidebar navigation for authenticated views. */

import { Outlet, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "@/hooks/useAuth";
import "./AppLayout.css";

export default function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  return (
    <div className="app-layout">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <nav className="app-sidebar" aria-label="Main navigation">
        <div className="sidebar-header">
          <h1 className="sidebar-logo">Marginalia</h1>
        </div>

        <div className="sidebar-nav">
          <NavLink
            to="/app/documents"
            className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}
          >
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
              <path d="M3 2.5A1.5 1.5 0 014.5 1h6.379a1.5 1.5 0 011.06.44l2.122 2.12A1.5 1.5 0 0114.5 4.622V15.5A1.5 1.5 0 0113 17H4.5A1.5 1.5 0 013 15.5v-13z" stroke="currentColor" strokeWidth="1.5"/>
              <path d="M6 9h6M6 12h4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
            </svg>
            Documents
          </NavLink>

          <NavLink
            to="/app/chat"
            className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}
          >
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
              <path d="M2 3.5A1.5 1.5 0 013.5 2h11A1.5 1.5 0 0116 3.5v8A1.5 1.5 0 0114.5 13H5.414a.5.5 0 00-.353.146l-2.56 2.561A.5.5 0 012 15.354V3.5z" stroke="currentColor" strokeWidth="1.5"/>
            </svg>
            Ask a question
          </NavLink>

          <NavLink
            to="/app/history"
            className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}
          >
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
              <circle cx="9" cy="9" r="7" stroke="currentColor" strokeWidth="1.5"/>
              <path d="M9 5v4l2.5 2.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
            </svg>
            History
          </NavLink>
        </div>

        <div className="sidebar-footer">
          <span className="sidebar-email" title={user?.email}>
            {user?.email}
          </span>
          <button onClick={handleLogout} className="btn btn-ghost btn-sm sidebar-logout">
            Sign out
          </button>
        </div>
      </nav>

      <main id="main-content" className="app-main">
        <Outlet />
      </main>
    </div>
  );
}
