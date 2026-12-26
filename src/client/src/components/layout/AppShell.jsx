import { useEffect, useRef, useState } from "react";
import { useTitle } from "../../context/TitleContext";
import Drawer from "./Drawer";
import SidebarNav from "./SidebarNav";
import TopBar from "./TopBar";
import { useMediaQuery } from "./useMediaQuery";
import styles from "./AppShell.module.css";

const STORAGE_KEY = "sidebar-open";

function readSavedSidebar() {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

export default function AppShell({ children }) {
  const isPhone = useMediaQuery("(max-width: 767px)");
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);
  const [isSidebarOpen, setIsSidebarOpen] = useState(() => {
    // Tablets start collapsed so the page has enough room
    const saved = readSavedSidebar();
    return saved === null ? window.innerWidth >= 1024 : saved === "true";
  });
  const menuButtonRef = useRef(null);
  const { title } = useTitle();

  useEffect(() => {
    document.title = title ? `${title} | Class Record System` : "Class Record System";
  }, [title]);

  const toggleSidebar = () => {
    const next = !isSidebarOpen;
    setIsSidebarOpen(next);
    try {
      localStorage.setItem(STORAGE_KEY, String(next));
    } catch {
      // Not saving the choice is fine
    }
  };

  const closeDrawer = () => {
    setIsDrawerOpen(false);
    menuButtonRef.current?.focus();
  };

  return (
    <div className={styles.shell}>
      <a href="#main" className={styles.skipLink}>Skip to content</a>
      <TopBar
        menuButtonRef={menuButtonRef}
        isMenuOpen={isPhone ? isDrawerOpen : isSidebarOpen}
        onMenuClick={isPhone ? () => setIsDrawerOpen(true) : toggleSidebar}
      />
      <div className={styles.body}>
        {!isPhone && (
          <aside className={`${styles.sidebar} ${isSidebarOpen ? "" : styles.sidebarCollapsed}`}>
            <SidebarNav collapsed={!isSidebarOpen} />
          </aside>
        )}
        <main id="main" tabIndex={-1} className={styles.main}>
          {title && <h1 className={styles.title}>{title}</h1>}
          {children}
        </main>
      </div>
      {isPhone && isDrawerOpen && <Drawer onClose={closeDrawer} />}
    </div>
  );
}
