import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useAuth } from '../auth/AuthContext.jsx';
import { api } from '../lib/api.js';

const CartContext = createContext(null);

/** The customer's bag, shared by the header count, product page and bag page. */
export function CartProvider({ children }) {
  const { user } = useAuth();
  const [cart, setCart] = useState(null);
  const isCustomer = user?.role === 'customer';

  const reload = useCallback(async () => {
    if (!isCustomer) return setCart(null);
    setCart(await api('/cart/'));
  }, [isCustomer]);

  useEffect(() => { reload().catch(() => setCart(null)); }, [reload]);

  async function add(productId, qty, options) {
    setCart(await api('/cart/', { method: 'POST', body: { product: productId, qty, options } }));
  }
  async function setQty(itemId, qty) {
    setCart(await api(`/cart/items/${itemId}/`, { method: 'PATCH', body: { qty } }));
  }
  async function remove(itemId) {
    setCart(await api(`/cart/items/${itemId}/`, { method: 'DELETE' }));
  }

  return (
    <CartContext.Provider value={{ cart, count: cart?.count || 0, reload, add, setQty, remove, enabled: isCustomer }}>
      {children}
    </CartContext.Provider>
  );
}

export function useCart() {
  return useContext(CartContext);
}
