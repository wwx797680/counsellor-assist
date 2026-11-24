import { Navigate, Route, Routes } from "react-router-dom";
import { AdminOnly, Layout } from "./components/Layout";
import { AskPage } from "./pages/Ask";
import { DashboardPage } from "./pages/Dashboard";
import { DocumentsPage } from "./pages/Documents";
import { EnquiriesPage } from "./pages/Enquiries";
import { EnquiryEditor } from "./pages/EnquiryEditor";
import { LoginPage } from "./pages/Login";
import { useAuth } from "./session";

export default function App() {
  const { session } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<Layout />}>
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/ask" element={<AskPage />} />
        <Route path="/enquiries" element={<EnquiriesPage />} />
        <Route path="/enquiries/new" element={<EnquiryEditor mode="new" />} />
        <Route path="/enquiries/:id" element={<EnquiryEditor mode="edit" />} />
        <Route element={<AdminOnly />}>
          <Route path="/documents" element={<DocumentsPage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to={session ? "/dashboard" : "/login"} replace />} />
    </Routes>
  );
}
