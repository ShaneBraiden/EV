import { Routes, Route, Navigate } from "react-router-dom";
import Sidebar from "@/components/Sidebar";
import Overview from "@/pages/Overview";
import Tyres from "@/pages/Tyres";
import Aero from "@/pages/Aero";
import Range from "@/pages/Range";

export default function App() {
    return (
        <div className="flex h-full">
            <Sidebar />
            <main className="flex-1 overflow-y-auto p-6">
                <Routes>
                    <Route path="/" element={<Overview />} />
                    <Route path="/tyres" element={<Tyres />} />
                    <Route path="/aero" element={<Aero />} />
                    <Route path="/range" element={<Range />} />
                    <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
            </main>
        </div>
    );
}
