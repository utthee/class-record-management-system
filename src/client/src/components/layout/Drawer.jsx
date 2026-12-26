import { useEffect, useRef } from "react";
import Icon from "./Icon";
import SidebarNav from "./SidebarNav";
import styles from "./Drawer.module.css";

/**
 * Phone menu. The native dialog keeps keyboard focus inside while it is open
 * and closes on Escape. `onClose` runs however it was closed.
 */
export default function Drawer({ onClose }) {
  const dialogRef = useRef(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog.open) dialog.showModal();
  }, []);

  const close = () => dialogRef.current.close();

  return (
    <dialog
      ref={dialogRef}
      className={styles.drawer}
      aria-label="Menu"
      onClose={onClose}
      onClick={(e) => {
        // Only the area outside the panel belongs to the dialog itself
        if (e.target === dialogRef.current) close();
      }}
    >
      <div className={styles.panel}>
        <div className={styles.header}>
          <span className={styles.name}>Class Record System</span>
          <button type="button" className={styles.close} onClick={close} aria-label="Close menu">
            <Icon name="close" />
          </button>
        </div>
        <div className={styles.body}>
          <SidebarNav onNavigate={close} />
        </div>
      </div>
    </dialog>
  );
}
