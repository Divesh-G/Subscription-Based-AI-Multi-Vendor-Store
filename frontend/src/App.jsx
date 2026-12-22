import { Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './auth/AuthContext.jsx';
import RequireRole from './auth/RequireRole.jsx';
import Login from './pages/Login.jsx';
import CategorySpecs from './pages/admin/CategorySpecs.jsx';
import Vendors from './pages/admin/Vendors.jsx';
import Home from './pages/shop/Home.jsx';
import Product from './pages/shop/Product.jsx';
import Search from './pages/shop/Search.jsx';
import Apply from './pages/vendor/Apply.jsx';
import Dashboard from './pages/vendor/Dashboard.jsx';
import ProductForm from './pages/vendor/ProductForm.jsx';
import Products from './pages/vendor/Products.jsx';

const vendor = (page) => <RequireRole role="vendor" activeShop>{page}</RequireRole>;
const admin = (page) => <RequireRole role="admin">{page}</RequireRole>;

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/search" element={<Search />} />
        <Route path="/products/:slug" element={<Product />} />
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Login />} />

        <Route path="/vendor/apply" element={<RequireRole role="vendor"><Apply /></RequireRole>} />
        <Route path="/vendor" element={vendor(<Dashboard />)} />
        <Route path="/vendor/products" element={vendor(<Products />)} />
        <Route path="/vendor/products/new" element={vendor(<ProductForm />)} />
        <Route path="/vendor/products/:id/edit" element={vendor(<ProductForm />)} />

        <Route path="/admin" element={<Navigate to="/admin/vendors" replace />} />
        <Route path="/admin/vendors" element={admin(<Vendors />)} />
        <Route path="/admin/categories" element={admin(<CategorySpecs />)} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AuthProvider>
  );
}
