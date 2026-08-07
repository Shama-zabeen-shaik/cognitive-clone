import { NavLink } from "react-router-dom";

const links = [
  { to: "/", label: "Today", icon: "01", group: "personal" },
  { to: "/signals", label: "My patterns", icon: "02", group: "personal" },
  { to: "/interventions", label: "Restore", icon: "03", group: "personal" },
  { to: "/system", label: "My devices", icon: "04", group: "foundation" },
  { to: "/watch", label: "My watch", icon: "05", group: "foundation" },
  { to: "/rb3", label: "Room context", icon: "06", group: "foundation" },
  { to: "/privacy", label: "Privacy", icon: "07", group: "foundation" },
];

const groups = [
  { key: "personal", label: "Your experience" },
  { key: "foundation", label: "Your foundation" },
];

export function Nav() {
  return (
    <nav className="nav">
      <div className="nav-brand">
        <span>
          <strong className="brand-wordmark">Seventh<span>Sense</span></strong>
          <small>Private cognitive companion</small>
        </span>
      </div>
      <div className="nav-links">
        {groups.map((group) => (
          <div className="nav-group" key={group.key}>
            <div className="nav-group-label">{group.label}</div>
            {links.filter((link) => link.group === group.key).map((link) => (
              <NavLink key={link.to} to={link.to} end={link.to === "/"} className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                <span className="nav-index">{link.icon}</span>
                <span>{link.label}</span>
                <span className="nav-arrow" aria-hidden="true">↗</span>
              </NavLink>
            ))}
          </div>
        ))}
      </div>
      <div className="nav-profile">
        <span className="initial-avatar" aria-hidden="true">SS</span>
        <span><strong>Local profile</strong><small>Stored only on this PC</small></span>
        <span className="privacy-lock" title="Local and private">●</span>
      </div>
    </nav>
  );
}
