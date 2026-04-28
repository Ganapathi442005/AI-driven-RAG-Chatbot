import React, { createContext, useContext, useState, useEffect } from 'react';

const AuthContext = createContext();

export const useAuth = () => useContext(AuthContext);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const API_BASE_URL =
    import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

  // 🔹 Load user from localStorage on app start
  useEffect(() => {
    try {
      const storedUser = localStorage.getItem('user');
      if (storedUser) {
        setUser(JSON.parse(storedUser));
      }
    } catch (err) {
      console.error("LocalStorage error:", err);
      localStorage.removeItem('user');
    }
    setLoading(false);
  }, []);

  // ==============================
  // 🔐 LOGIN
  // ==============================
  const login = async (email, password) => {
    try {
      const response = await fetch(`${API_BASE_URL}/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });

      const data = await response.json();
      console.log("Login response:", data);

      if (!response.ok) {
        return false;
      }

      setUser(data);
      localStorage.setItem('user', JSON.stringify(data));

      return true;

    } catch (error) {
      console.error('Login error:', error);
      return false;
    }
  };

  // ==============================
  // 🔥 SIGNUP (FULLY FIXED)
  // ==============================
  const signup = async (name, email, password) => {
    try {
      const response = await fetch(`${API_BASE_URL}/signup`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, email, password }),
      });

      const data = await response.json();
      console.log("Signup response:", data);

      if (!response.ok) {
        return false;
      }

      // ✅ store user directly after signup
      setUser(data);
      localStorage.setItem('user', JSON.stringify(data));

      return true;

    } catch (error) {
      console.error('Signup error:', error);
      return false;
    }
  };

  // ==============================
  // 🚪 LOGOUT
  // ==============================
  const logout = () => {
    setUser(null);
    localStorage.removeItem('user');
  };

  // ==============================
  // 🔹 CONTEXT VALUE
  // ==============================
  return (
    <AuthContext.Provider
      value={{
        user,
        login,
        signup,
        logout,
        loading,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};