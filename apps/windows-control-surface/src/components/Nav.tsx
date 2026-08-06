import { NavLink } from "react-router-dom";

const links = [
  { to: "/", label: "Live State" },
  { to: "/signals", label: "Signal Explorer" },
  { to: "/training", label: "ML Training" },
  { to: "/registry", label: "Model Registry" },
  { to: "/interventions", label: "Intervention Outcomes" },
  { to: "/system", label: "System & Devices" },
  { to: "/phone", label: "Phone Device" },
  { to: "/watch", label: "Watch Device" },
  { to: "/rb3", label: "RB3 Vision Kit" },
  { to: "/privacy", label: "Privacy & Limitations" },
];

export function Nav() {
  return (
    <nav className="nav">
      <div className="nav-brand">Seventh Sense</div>
      <div className="nav-links">
        {links.map((l) => (
          <NavLink key={l.to} to={l.to} end={l.to === "/"} className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            {l.label}
          </NavLink>
        ))}
      </div>
    </nav>
  );
}
