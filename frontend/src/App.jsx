import { Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './auth/AuthContext.jsx';
import RequireRole from './auth/RequireRole.jsx';
import Login from './pages/Login.jsx';
import Placeholder from './pages/Placeholder.jsx';
import Vendors from './pages/admin/Vendors.jsx';
import Apply from './pages/vendor/Apply.jsx';
import Dashboard from './pages/vendor/Dashboard.jsx';

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/" element={<Placeholder />} />
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Login />} />

        <Route path="/vendor/apply" element={<RequireRole role="vendor"><Apply /></RequireRole>} />
        <Route path="/vendor" element={<RequireRole role="vendor" activeShop><Dashboard /></RequireRole>} />

        <Route path="/admin" element={<Navigate to="/admin/vendors" replace />} />
        <Route path="/admin/vendors" element={<RequireRole role="admin"><Vendors /></RequireRole>} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AuthProvider>
  );
}
