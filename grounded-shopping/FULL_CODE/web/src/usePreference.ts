import { useCallback, useState } from "react";

/** A boolean UI preference remembered in this browser when storage is available. */
export function usePreference(key: string, initial: boolean): [boolean, (value: boolean) => void] {
  const [value, setValue] = useState(() => {
    try {
      const stored = localStorage.getItem(key);
      return stored === null ? initial : stored === "true";
    } catch {
      return initial;
    }
  });
  const update = useCallback(
    (next: boolean) => {
      setValue(next);
      try {
        localStorage.setItem(key, String(next));
      } catch {
        // Private mode or blocked storage: the preference lasts for this tab only.
      }
    },
    [key],
  );
  return [value, update];
}
