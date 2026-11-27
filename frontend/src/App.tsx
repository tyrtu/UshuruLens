import { Navigate, Route, Routes } from "react-router-dom";

import { Layout } from "./components/Layout";
import { RequireAuth } from "./lib/auth";
import { AuditLogPage } from "./pages/AuditLog";
import { BusinessDetailPage } from "./pages/BusinessDetail";
import { BusinessesPage } from "./pages/Businesses";
import { DashboardPage } from "./pages/Dashboard";
import { DataQualityPage } from "./pages/DataQuality";
import { DatasetsPage } from "./pages/Datasets";
import { FlagDetailPage } from "./pages/FlagDetail";
import { FlagsPage } from "./pages/Flags";
import { LoginPage } from "./pages/Login";
import { NotFoundPage } from "./pages/NotFound";
import { ReportsPage } from "./pages/Reports";
import { ReviewQueuePage } from "./pages/ReviewQueue";
import { TransactionDetailPage } from "./pages/TransactionDetail";
import { TransactionsPage } from "./pages/Transactions";
import { UsersPage } from "./pages/Users";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route path="/" element={<DashboardPage />} />
        <Route path="/businesses" element={<BusinessesPage />} />
        <Route path="/businesses/:id" element={<BusinessDetailPage />} />
        <Route path="/transactions" element={<TransactionsPage />} />
        <Route path="/transactions/:id" element={<TransactionDetailPage />} />
        <Route path="/review-queue" element={<ReviewQueuePage />} />
        <Route path="/flags" element={<FlagsPage />} />
        <Route path="/flags/:publicId" element={<FlagDetailPage />} />
        <Route path="/data-quality" element={<DataQualityPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/datasets" element={<DatasetsPage />} />
        <Route path="/audit-log" element={<AuditLogPage />} />
        <Route path="/users" element={<UsersPage />} />
        <Route path="/404" element={<NotFoundPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/404" replace />} />
    </Routes>
  );
}
