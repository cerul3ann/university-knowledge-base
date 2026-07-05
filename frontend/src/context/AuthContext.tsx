import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import type { ReactNode } from "react";
import {
  changePassword as changePasswordRequest,
  changeUsername as changeUsernameRequest,
  clearToken,
  fetchCurrentUser,
  login as loginRequest,
  logout as logoutRequest,
  register as registerRequest,
  SessionExpiredError,
  setToken,
  setUnauthorizedHandler,
  updateProfile as updateProfileRequest,
} from "../services/api";
import type { User } from "../types";

interface AuthContextValue {
  user: User | null;
  initializing: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  updateDisplayName: (displayName: string) => Promise<void>;
  changeUsername: (
    newUsername: string,
    currentPassword: string,
  ) => Promise<void>;
  changePassword: (
    currentPassword: string,
    newPassword: string,
  ) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [initializing, setInitializing] = useState(true);

  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null));
    return () => setUnauthorizedHandler(null);
  }, []);

  // Restore the session on load by validating a stored token against the API.
  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const current = await fetchCurrentUser();
        if (active) {
          setUser(current);
        }
      } catch {
        clearToken();
      } finally {
        if (active) {
          setInitializing(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const response = await loginRequest(username, password);
    setToken(response.access_token);
    setUser(response.user);
  }, []);

  // Registration is followed by an automatic login.
  const register = useCallback(
    async (username: string, password: string) => {
      await registerRequest(username, password);
      await login(username, password);
    },
    [login],
  );

  const logout = useCallback(async () => {
    await logoutRequest();
    setUser(null);
  }, []);

  // Drop the session when a profile request reports an expired or revoked token.
  const runProfileRequest = useCallback(
    async <T,>(request: () => Promise<T>): Promise<T> => {
      try {
        return await request();
      } catch (err) {
        if (err instanceof SessionExpiredError) {
          clearToken();
          setUser(null);
        }
        throw err;
      }
    },
    [],
  );

  const updateDisplayName = useCallback(
    async (displayName: string) => {
      const updated = await runProfileRequest(() =>
        updateProfileRequest(displayName),
      );
      setUser(updated);
    },
    [runProfileRequest],
  );

  const changeUsername = useCallback(
    async (newUsername: string, currentPassword: string) => {
      const updated = await runProfileRequest(() =>
        changeUsernameRequest(newUsername, currentPassword),
      );
      setUser(updated);
    },
    [runProfileRequest],
  );

  // The backend revokes the token on password change, so drop the session.
  const changePassword = useCallback(
    async (currentPassword: string, newPassword: string) => {
      await runProfileRequest(() =>
        changePasswordRequest(currentPassword, newPassword),
      );
      clearToken();
      setUser(null);
    },
    [runProfileRequest],
  );

  const value = useMemo(
    () => ({
      user,
      initializing,
      login,
      register,
      logout,
      updateDisplayName,
      changeUsername,
      changePassword,
    }),
    [
      user,
      initializing,
      login,
      register,
      logout,
      updateDisplayName,
      changeUsername,
      changePassword,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (context === null) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
