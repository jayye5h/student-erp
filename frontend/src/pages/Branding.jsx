import { useAuth } from "@/context/AuthContext";
import { PageHeader, Panel } from "@/components/common";
import { LogoUploader } from "@/components/LogoUploader";

export default function Branding() {
  const { user, checkAuth } = useAuth();
  return (
    <div>
      <PageHeader eyebrow="Branding" title="Institution branding" subtitle="The logo you upload appears across the portal, report cards, admit cards and the public admission form." />
      <Panel title="Institution logo" testid="branding-panel">
        <LogoUploader currentLogo={user.tenant?.logo} onUploaded={() => checkAuth()} />
      </Panel>
    </div>
  );
}
