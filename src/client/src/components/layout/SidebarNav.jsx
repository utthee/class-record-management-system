import { NavLink, useLocation } from "react-router-dom";
import { useClasses } from "../../context/classesContext";
import Icon from "./Icon";
import { classPath, groupClassesByTerm } from "../../lib/classes";
import styles from "./SidebarNav.module.css";

const linkClass = ({ isActive }) => `${styles.link} ${isActive ? styles.active : ""}`;

function ClassList({ onNavigate }) {
  const { classes, status, reload } = useClasses();
  const { pathname } = useLocation();

  if (classes.length === 0) {
    if (status === "loading") return <p className={styles.note} role="status">Loading classes…</p>;
    if (status === "error") {
      return (
        <div className={styles.note} role="alert">
          <p>Your classes could not be loaded.</p>
          <button type="button" className={styles.retry} onClick={reload}>Try again</button>
        </div>
      );
    }
    return <p className={styles.note}>No classes yet.</p>;
  }

  return groupClassesByTerm(classes).map((term, index) => {
    const hasCurrent = term.classes.some((item) => pathname.startsWith(classPath(item)));
    return (
      <details key={term.key} className={styles.term} open={index === 0 || hasCurrent}>
        <summary className={styles.termName}>
          <Icon name="chevron" size={16} />
          <span>{term.key}</span>
          <span className={styles.count} aria-label={`${term.classes.length} classes`}>{term.classes.length}</span>
        </summary>
        <ul>
          {term.classes.map((item) => (
            <li key={classPath(item)}>
              <NavLink
                to={classPath(item)}
                className={linkClass}
                onClick={onNavigate}
                title={`${item.subject_code} ${item.section_code}: ${item.subject_name}`}
              >
                <span className={styles.classText}>
                  <span className={styles.classCode}>{item.subject_code} · {item.section_code}</span>
                  <span className={styles.className}>{item.subject_name}</span>
                </span>
              </NavLink>
            </li>
          ))}
        </ul>
      </details>
    );
  });
}

/** `collapsed` shows only the Home and Profile icons. */
export default function SidebarNav({ collapsed = false, onNavigate }) {
  const mainLink = (to, icon, label) => (
    <NavLink to={to} className={linkClass} onClick={onNavigate} aria-label={label} title={collapsed ? label : undefined}>
      <Icon name={icon} />
      {!collapsed && <span>{label}</span>}
    </NavLink>
  );

  return (
    <nav aria-label="Main" className={`${styles.nav} ${collapsed ? styles.collapsed : ""}`}>
      {mainLink("/dashboard", "home", "Home")}
      {!collapsed && (
        <section className={styles.classes} aria-labelledby="my-classes">
          <h2 id="my-classes" className={styles.heading}>My classes</h2>
          <ClassList onNavigate={onNavigate} />
        </section>
      )}
      <div className={styles.bottom}>{mainLink("/profile", "person", "Profile")}</div>
    </nav>
  );
}
