import { Navigate, Route, Routes } from "react-router-dom";
import { useSession } from "./store";
import Layout from "./components/Layout";
import Landing from "./pages/Landing";
import Login from "./pages/Login";
import Vertical from "./pages/Vertical";
import Diagnostic from "./pages/Diagnostic";
import Apply from "./pages/Apply";
import Webinar from "./pages/Webinar";
import Onboarding from "./pages/Onboarding";
import Reveal from "./pages/Reveal";
import AgentWorkspace from "./pages/AgentWorkspace";
import Dashboard from "./pages/Dashboard";
import Pipeline from "./pages/Pipeline";
import DealDetail from "./pages/DealDetail";
import Contacts from "./pages/Contacts";
import MapPage from "./pages/MapPage";
import Marketing from "./pages/Marketing";
import DocumentsPage from "./pages/DocumentsPage";
import Manage from "./pages/Manage";
import Markets from "./pages/Markets";
import Settings from "./pages/Settings";
import Dialer from "./pages/Dialer";
import Messages from "./pages/Messages";
import Work from "./pages/Work";
import Connections from "./pages/Connections";
import Academy from "./pages/Academy";
import Network from "./pages/Network";
import Membership from "./pages/Membership";

export default function App() {
  const { user, onboarded, loading } = useSession();

  if (loading) {
    return <div className="empty" style={{ paddingTop: 120 }}>DealFlow is loading.</div>;
  }
  if (!user) {
    return (
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/for/:industry" element={<Vertical />} />
        <Route path="/diagnostic" element={<Diagnostic />} />
        <Route path="/apply" element={<Apply />} />
        <Route path="/webinar" element={<Webinar />} />
        <Route path="/briefing" element={<Webinar />} />
        <Route path="/intelligence" element={<Navigate to="/login" replace />} />
        <Route path="/work" element={<Navigate to="/login" replace />} />
        <Route path="/connections" element={<Navigate to="/login" replace />} />
        <Route path="/academy" element={<Navigate to="/login" replace />} />
        <Route path="/network" element={<Navigate to="/login" replace />} />
        <Route path="/membership" element={<Navigate to="/login" replace />} />
        <Route path="*" element={<Landing />} />
      </Routes>
    );
  }
  if (!onboarded) {
    return (
      <Routes>
        <Route path="/reveal" element={<Reveal />} />
        <Route path="*" element={<Onboarding />} />
      </Routes>
    );
  }
  return (
    <Routes>
      <Route path="/reveal" element={<Reveal />} />
      <Route element={<Layout />}>
        <Route path="/" element={<AgentWorkspace />} />
        <Route path="/intelligence" element={<AgentWorkspace />} />
        <Route path="/work" element={<Work />} />
        <Route path="/connections" element={<Connections />} />
        <Route path="/academy" element={<Academy />} />
        <Route path="/network" element={<Network />} />
        <Route path="/membership" element={<Membership />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/pipeline" element={<Pipeline />} />
        <Route path="/deals/:id" element={<DealDetail />} />
        <Route path="/contacts" element={<Contacts />} />
        <Route path="/map" element={<MapPage />} />
        <Route path="/marketing" element={<Marketing />} />
        <Route path="/dialer" element={<Dialer />} />
        <Route path="/messages" element={<Messages />} />
        <Route path="/documents" element={<DocumentsPage />} />
        <Route path="/manage" element={<Manage />} />
        <Route path="/markets" element={<Markets />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/intelligence" />} />
      </Route>
    </Routes>
  );
}
