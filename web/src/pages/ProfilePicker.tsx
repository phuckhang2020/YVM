import { useState } from "react";
import { useNavigate } from "react-router";
import { errorMessage, publicApi, tokens, unwrap, type ProfilePublic } from "../api/client";
import { AdminButton } from "../components/AdminButton";
import { LockIcon } from "../components/Icons";
import { Logo } from "../components/AppShell";
import { PinPad } from "../components/PinPad";
import { Avatar, Empty, ErrorBox, Modal, Spinner } from "../components/ui";
import { useAsync } from "../lib/useAsync";
import { useSession } from "../session";
import { useI18n } from "../i18n";

export default function ProfilePicker() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const { refresh } = useSession();
  const profiles = useAsync(async () => unwrap(await publicApi.GET("/api/v1/profiles")), []);
  const [pinFor, setPinFor] = useState<ProfilePublic | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  const login = async (profile: ProfilePublic, pin?: string) => {
    setBusy(true);
    setError(undefined);
    try {
      const res = unwrap(
        await publicApi.POST("/api/v1/auth/profile/{profile_id}", {
          params: { path: { profile_id: profile.id } },
          body: { pin: pin ?? null },
        }),
      );
      tokens.setProfile(res.access_token);
      await refresh();
      setPinFor(null);
      navigate("/");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const choose = (p: ProfilePublic) => {
    setError(undefined);
    if (p.has_pin) setPinFor(p);
    else void login(p);
  };

  return (
    <div className="safe-top flex min-h-dvh flex-col">
      <header className="flex h-14 items-center justify-between px-4 sm:px-6">
        <Logo />
        <AdminButton />
      </header>
      <main className="flex flex-1 flex-col items-center justify-center px-6 pb-16">
        <h1 className="mb-10 text-center text-3xl font-bold sm:text-4xl">{t("picker.title")}</h1>
        {profiles.loading && <Spinner />}
        {profiles.error ? <ErrorBox error={profiles.error} onRetry={profiles.reload} /> : null}
        {profiles.data && profiles.data.length === 0 && (
          <Empty title={t("picker.empty")}>{t("picker.emptyHint")}</Empty>
        )}
        {profiles.data && profiles.data.length > 0 && (
          <ul className="flex max-w-3xl flex-wrap justify-center gap-6 sm:gap-10">
            {profiles.data.map((p) => (
              <li key={p.id}>
                <button
                  onClick={() => choose(p)}
                  disabled={busy}
                  className="group flex w-28 flex-col items-center gap-3 sm:w-32"
                >
                  <span className="rounded-full ring-0 ring-fg transition group-hover:ring-4 group-focus-visible:ring-4">
                    <Avatar id={p.id} name={p.name} avatar={p.avatar} size={112} />
                  </span>
                  <span className="flex items-center gap-1.5 text-center text-lg text-muted group-hover:text-fg">
                    {p.name}
                    {p.has_pin && <LockIcon width={14} height={14} aria-label={t("picker.hasPin")} />}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {error && !pinFor && <p className="mt-6 text-accent">{error}</p>}
      </main>

      <Modal open={!!pinFor} onClose={() => setPinFor(null)} title={pinFor ? t("pin.title", { name: pinFor.name }) : ""}>
        {pinFor && <PinPad onSubmit={(pin) => login(pinFor, pin)} busy={busy} error={error} length={pinFor.pin_length} />}
      </Modal>
    </div>
  );
}
