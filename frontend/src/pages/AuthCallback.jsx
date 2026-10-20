import { useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { useAuth, homePath } from "@/context/AuthContext";

export default function AuthCallback() {
  const done = useRef(false);
  const navigate = useNavigate();
  const { setUser } = useAuth();

  useEffect(() => {
    if (done.current) return;
    done.current = true;
    const m = window.location.hash.match(/session_id=([^&]+)/);
    const sid = m ? decodeURIComponent(m[1]) : null;
    window.history.replaceState(null, "", window.location.pathname);
    if (!sid) {
      navigate("/login", { replace: true });
      return;
    }
    api
      .post("/auth/google/session", { session_id: sid })
      .then(({ data }) => {
        setUser(data);
        navigate(homePath(data), { replace: true, state: { user: data } });
      })
      .catch((e) => {
        setUser(false);
        toast.error(errMsg(e));
        navigate("/login", { replace: true });
      });
  }, [navigate, setUser]);

  return null;
}
