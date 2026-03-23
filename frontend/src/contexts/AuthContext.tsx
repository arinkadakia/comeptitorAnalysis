"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { authApi, type AuthResponse } from "@/lib/api";

interface User {
  id: string;
  name: string;
  email: string;
}

interface AuthContextType {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Restore session from localStorage on mount
    const token = localStorage.getItem("auth_token");
    const stored = localStorage.getItem("auth_user");
    if (token && stored) {
      try {
        setUser(JSON.parse(stored));
      } catch {
        localStorage.removeItem("auth_token");
        localStorage.removeItem("auth_user");
      }
    }
    setLoading(false);
  }, []);

  function saveSession(data: AuthResponse) {
    localStorage.setItem("auth_token", data.access_token);
    const u: User = { id: data.user_id, name: data.name, email: data.email };
    localStorage.setItem("auth_user", JSON.stringify(u));
    setUser(u);
  }

  async function login(email: string, password: string) {
    const data = await authApi.login(email, password);
    saveSession(data);
  }

  async function register(name: string, email: string, password: string) {
    const data = await authApi.register(name, email, password);
    saveSession(data);
  }

  function logout() {
    localStorage.removeItem("auth_token");
    localStorage.removeItem("auth_user");
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
