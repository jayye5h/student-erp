import { createContext, useContext, useEffect, useState } from "react";
import { Palette } from "lucide-react";
import { useLocation } from "react-router-dom";

const KEY = "erp_theme";
const ThemeCtx = createContext({ theme: "playful", setTheme: () => {} });

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(() => localStorage.getItem(KEY) || "playful");
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem(KEY, theme);
  }, [theme]);
  return <ThemeCtx.Provider value={{ theme, setTheme }}>{children}</ThemeCtx.Provider>;
}

export const useTheme = () => useContext(ThemeCtx);
export const usePlayful = () => useContext(ThemeCtx).theme === "playful";

export function ThemeSwitch({ inline = false }) {
  const { theme, setTheme } = useTheme();
  const { pathname } = useLocation();
  if (!inline && pathname === "/") return null;
  const pos = inline ? "" : "fixed bottom-3 right-3 z-[9999] lg:bottom-auto lg:right-auto lg:left-1/2 lg:top-2 lg:-translate-x-1/2";
  return (
    <div data-testid="theme-switcher" className={`no-print ${pos} flex items-center gap-1 rounded-full border border-indigo-100 bg-white/90 p-1 text-xs font-semibold shadow-lg backdrop-blur-xl`}>
      <Palette className="ml-1.5 h-3.5 w-3.5 text-indigo-500" />
      {[["classic", "Classic"], ["playful", "Playful"]].map(([k, l]) => (
        <button key={k} type="button" data-testid={`theme-btn-${k}`} aria-pressed={theme === k} onClick={() => setTheme(k)}
          className={`rounded-full px-3 py-1 transition-colors ${theme === k ? "bg-indigo-600 text-white" : "text-slate-500 hover:text-indigo-700"}`}>{l}</button>
      ))}
    </div>
  );
}
