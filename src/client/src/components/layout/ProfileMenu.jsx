import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import Icon from "./Icon";
import styles from "./ProfileMenu.module.css";

export default function ProfileMenu() {
  const [isOpen, setIsOpen] = useState(false);
  const [pictureFailed, setPictureFailed] = useState(false);
  const wrapperRef = useRef(null);
  const buttonRef = useRef(null);
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (!isOpen) return;

    const handlePointerDown = (e) => {
      if (!wrapperRef.current.contains(e.target)) setIsOpen(false);
    };
    const handleKeyDown = (e) => {
      if (e.key !== "Escape") return;
      setIsOpen(false);
      buttonRef.current.focus();
    };
    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen]);

  const handleSignOut = async () => {
    try {
      await fetch("/api/auth/signout", { method: "POST" });
    } catch (error) {
      console.error("Sign out failed:", error);
    }
    logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className={styles.wrapper} ref={wrapperRef}>
      <button
        type="button"
        ref={buttonRef}
        className={styles.trigger}
        aria-label="Account menu"
        aria-expanded={isOpen}
        aria-controls="account-menu"
        onClick={() => setIsOpen((open) => !open)}
      >
        {user?.picture && !pictureFailed ? (
          <img src={user.picture} alt="" referrerPolicy="no-referrer" onError={() => setPictureFailed(true)} />
        ) : (
          <Icon name="person" />
        )}
      </button>

      {isOpen && (
        <div id="account-menu" className={styles.menu}>
          <div className={styles.account}>
            <strong>{user?.name}</strong>
            <span>{user?.email}</span>
          </div>
          <Link to="/profile" className={styles.item} onClick={() => setIsOpen(false)}>
            <Icon name="person" size={20} />
            Profile
          </Link>
          <button type="button" className={styles.item} onClick={handleSignOut}>
            <Icon name="signOut" size={20} />
            Sign out
          </button>
        </div>
      )}
    </div>
  );
}
