import { useEffect, useState } from "react";
import { useGetMe, useLogout } from "@workspace/api-client-react";

export function useAuth() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("auth_token"));

  const { data: user, isLoading: isUserLoading, refetch } = useGetMe({
    query: {
      enabled: !!token,
      retry: false,
    }
  });

  const logoutMutation = useLogout();

  const isLoading = isUserLoading && !!token;
  const isAuthenticated = !!token && !!user;

  // Sync token to localStorage and update state
  const login = (newToken: string) => {
    localStorage.setItem("auth_token", newToken);
    setToken(newToken);
    // Let the useGetMe query refetch automatically now that token is set
  };

  const logout = async () => {
    try {
      if (token) {
        await logoutMutation.mutateAsync(undefined);
      }
    } catch (err) {
      console.error("Logout failed on server, clearing locally", err);
    } finally {
      localStorage.removeItem("auth_token");
      setToken(null);
    }
  };

  return {
    user,
    token,
    isLoading,
    isAuthenticated,
    login,
    logout
  };
}
