import { Navigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Panel } from "@/components/common";
import { LogoUploader } from "@/components/LogoUploader";

export default function Branding() {
  const { user, checkAuth, has } = useAuth();
  if (!has("institution_admin", "campus_admin")) return <Navigate to="/app" replace />;
  return (
    <div>
      <PageHeader eyebrow="Branding" title="Institution branding" subtitle="The logo you upload appears across the portal, report cards, admit cards and the public admission form." />
      <Panel title="Institution logo" testid="branding-panel">
        <LogoUploader currentLogo={user.tenant?.logo} onUploaded={() => checkAuth()} />
      </Panel>
    </div>
  );
}
