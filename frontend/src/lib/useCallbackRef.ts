import { useCallback, useLayoutEffect, useRef } from "react";

/**
 * Returns a stable function identity that always invokes the latest `callback`.
 * Lets effects depend on a handler without re-running when the handler's
 * closure changes (avoids stale closures and effect thrash).
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function useCallbackRef<T extends (...args: any[]) => any>(callback: T): T {
  const ref = useRef(callback);
  useLayoutEffect(() => {
    ref.current = callback;
  });
  return useCallback(((...args: unknown[]) => ref.current(...args)) as T, []);
}


