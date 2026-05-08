import { NavLink } from "react-router-dom";
import { Activity, Disc, Wind, Gauge } from "lucide-react";
import { cn } from "@/lib/utils";

const NAV = [
    { to: "/", label: "Overview", icon: Activity },
    { to: "/tyres", label: "Tyres", icon: Disc },
    { to: "/aero", label: "Aero", icon: Wind },
    { to: "/range", label: "Range", icon: Gauge },
];

export default function Sidebar() {
    return (
        <aside className="w-60 shrink-0 border-r border-slate-800 bg-slate-900/50 px-4 py-6">
            <header className="mb-8 px-2">
                <div className="text-xs uppercase tracking-widest text-slate-500">Wheels India</div>
                <div className="mt-1 text-2xl font-semibold tracking-tight">AXIOM-W</div>
                <div className="mt-1 text-xs text-slate-500">EV Wheel Intelligence</div>
            </header>
            <nav className="space-y-1">
                {NAV.map(({ to, label, icon: Icon }) => (
                    <NavLink
                        key={to}
                        to={to}
                        end={to === "/"}
                        className={({ isActive }) =>
                            cn(
                                "flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition",
                                isActive
                                    ? "bg-slate-800 text-fg"
                                    : "text-slate-400 hover:bg-slate-800/40 hover:text-fg",
                            )
                        }
                    >
                        <Icon className="size-4" aria-hidden />
                        {label}
                    </NavLink>
                ))}
            </nav>
            <footer className="absolute bottom-4 px-2 text-[10px] text-slate-600">
                v0.1.0-w1 · Patent-relevant — private repo
            </footer>
        </aside>
    );
}
