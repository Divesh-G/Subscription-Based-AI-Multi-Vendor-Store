import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, tokens } from '../lib/api.js';

const AuthContext = createContext(null);

/** Where each role lands after logging in. */
export function homeFor(user) {
  if (!user) return '/login';
  if (user.role === 'admin') return '/admin/vendors';
  if (user.role === 'vendor') return user.shop?.status === 'active' ? '/vendor' : '/vendor/apply';
  return '/';
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const reloadUser = useCallback(async () => {
    if (!tokens.access() && !tokens.refresh()) {
      setUser(null);
      return null;
    }
    try {
      const me = await api('/me/');
      setUser(me);
      return me;
    } catch {
      tokens.clear();
      setUser(null);
      return null;
    }
  }, []);

  useEffect(() => {
    reloadUser().finally(() => setLoading(false));
  }, [reloadUser]);

  async function login(email, password, remember) {
    const data = await api('/auth/login/', { method: 'POST', body: { email, password }, auth: false });
    tokens.clear();
    tokens.set(data, remember);
    setUser(data.user);
    return data.user;
  }

  async function register(fields) {
    const data = await api('/auth/register/', { method: 'POST', body: fields, auth: false });
    tokens.clear();
    tokens.set(data, true);
    setUser(data.user);
    return data.user;
  }

  function logout() {
    tokens.clear();
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, reloadUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
