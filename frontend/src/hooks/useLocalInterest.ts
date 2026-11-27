import { useState } from "react";

export function useLocalInterest(area: string): [boolean, () => void] {
  const key = `interviewer.future-interest.${area}`;
  const [interested, setInterested] = useState(() => localStorage.getItem(key) === "yes");
  function toggle() {
    setInterested((current) => {
      const next = !current;
      if (next) localStorage.setItem(key, "yes");
      else localStorage.removeItem(key);
      return next;
    });
  }
  return [interested, toggle];
}
