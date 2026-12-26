import { Link } from "react-router-dom";
import Icon from "./Icon";
import ProfileMenu from "./ProfileMenu";
import styles from "./TopBar.module.css";

export default function TopBar({ menuButtonRef, isMenuOpen, onMenuClick }) {
  return (
    <header className={styles.bar}>
      <button
        type="button"
        ref={menuButtonRef}
        className={styles.menuButton}
        aria-label="Main menu"
        aria-expanded={isMenuOpen}
        onClick={onMenuClick}
      >
        <Icon name="menu" />
      </button>
      <Link to="/dashboard" className={styles.name}>Class Record System</Link>
      <ProfileMenu />
    </header>
  );
}
