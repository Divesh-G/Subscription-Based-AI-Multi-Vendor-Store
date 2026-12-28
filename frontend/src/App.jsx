import { Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './auth/AuthContext.jsx';
import RequireRole from './auth/RequireRole.jsx';
import { CartProvider } from './cart/CartContext.jsx';
import Login from './pages/Login.jsx';
import Account from './pages/account/Account.jsx';
import CategorySpecs from './pages/admin/CategorySpecs.jsx';
import Plans from './pages/admin/Plans.jsx';
import Vendors from './pages/admin/Vendors.jsx';
import Cart from './pages/shop/Cart.jsx';
import Checkout from './pages/shop/Checkout.jsx';
import Home from './pages/shop/Home.jsx';
import Order from './pages/shop/Order.jsx';
import Plus from './pages/shop/Plus.jsx';
import Product from './pages/shop/Product.jsx';
import Search from './pages/shop/Search.jsx';
import Apply from './pages/vendor/Apply.jsx';
import Dashboard from './pages/vendor/Dashboard.jsx';
import Orders from './pages/vendor/Orders.jsx';
import ProductForm from './pages/vendor/ProductForm.jsx';
import Products from './pages/vendor/Products.jsx';
import Storefront from './pages/shop/Storefront.jsx';
import Compare from './pages/shop/Compare.jsx';
import Matches from './pages/admin/Matches.jsx';
import Flags from './pages/admin/Flags.jsx';
import Overview from './pages/admin/Overview.jsx';
import Refunds from './pages/admin/Refunds.jsx';
import TrustScore from './pages/vendor/TrustScore.jsx';
import VendorPlan from './pages/vendor/Plan.jsx';

const customer = (page) => <RequireRole role="customer">{page}</RequireRole>;
const vendor = (page) => <RequireRole role="vendor" activeShop>{page}</RequireRole>;
const admin = (page) => <RequireRole role="admin">{page}</RequireRole>;

export default function App() {
  return (
    <AuthProvider>
      <CartProvider>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/search" element={<Search />} />
          <Route path="/products/:slug" element={<Product />} />
          <Route path="/products/:slug/compare" element={<Compare />} />
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Login />} />

          <Route path="/cart" element={customer(<Cart />)} />
          <Route path="/checkout" element={customer(<Checkout />)} />
          <Route path="/orders/:number" element={customer(<Order />)} />
          <Route path="/account" element={customer(<Account />)} />
          <Route path="/plus" element={<Plus />} />
          <Route path="/vendors/:slug" element={<Storefront />} />

          <Route path="/vendor/apply" element={<RequireRole role="vendor"><Apply /></RequireRole>} />
          <Route path="/vendor" element={vendor(<Dashboard />)} />
          <Route path="/vendor/products" element={vendor(<Products />)} />
          <Route path="/vendor/products/new" element={vendor(<ProductForm />)} />
          <Route path="/vendor/products/:id/edit" element={vendor(<ProductForm />)} />
          <Route path="/vendor/orders" element={vendor(<Orders />)} />
          <Route path="/vendor/trust-score" element={vendor(<TrustScore />)} />
          <Route path="/vendor/plan" element={vendor(<VendorPlan />)} />

          <Route path="/admin" element={admin(<Overview />)} />
          <Route path="/admin/vendors" element={admin(<Vendors />)} />
          <Route path="/admin/categories" element={admin(<CategorySpecs />)} />
          <Route path="/admin/plans" element={admin(<Plans />)} />
          <Route path="/admin/matches" element={admin(<Matches />)} />
          <Route path="/admin/flags" element={admin(<Flags />)} />
          <Route path="/admin/refunds" element={admin(<Refunds />)} />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </CartProvider>
    </AuthProvider>
  );
}
