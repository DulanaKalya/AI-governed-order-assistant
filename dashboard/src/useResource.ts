import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "./api";

export type Resource<T> =
  | { state: "loading" }
  | { state: "ready"; data: T }
  | { state: "error"; error: ApiError };

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError ? error : new ApiError(0, String(error), null);
}

/** Fetch one endpoint; errors are kept as values so a page can show them. */
export function useResource<T>(path: string, onSessionEnded: () => void) {
  const [resource, setResource] = useState<Resource<T>>({ state: "loading" });

  const reload = useCallback(async () => {
    try {
      setResource({ state: "ready", data: await api<T>(path) });
    } catch (error) {
      const apiError = toApiError(error);
      if (apiError.status === 401) return onSessionEnded();
      setResource({ state: "error", error: apiError });
    }
  }, [path, onSessionEnded]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return [resource, reload] as const;
}
