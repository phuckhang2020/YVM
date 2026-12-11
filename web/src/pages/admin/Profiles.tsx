import { useEffect, useState, type FormEvent } from "react";
import { adminApi, errorMessage, unwrap, type AdminProfile, type Category } from "../../api/client";
import { Avatar, Modal, Spinner, Toggle } from "../../components/ui";
import { useAsync } from "../../lib/useAsync";
import { AVATAR_EMOJIS, Badge, Button, Card, CategoryPicker, ConfirmDialog, Field, PageTitle, inputClass, useToast } from "./kit";
import { useI18n } from "../../i18n";

export default function Profiles() {
  const { t } = useI18n();
  const toast = useToast();
  const data = useAsync(async () => {
    const [profiles, categories] = await Promise.all([
      adminApi.GET("/api/v1/admin/profiles").then(unwrap),
      adminApi.GET("/api/v1/admin/categories").then(unwrap),
    ]);
    return { profiles, categories };
  }, []);
  const [profiles, setProfiles] = useState<AdminProfile[]>([]);
  const [editing, setEditing] = useState<AdminProfile | "new" | null>(null);
  const [deleting, setDeleting] = useState<AdminProfile | null>(null);

  useEffect(() => {
    if (data.data) setProfiles(data.data.profiles);
  }, [data.data]);
  const categories = data.data?.categories ?? [];
  const catName = (id: number) => categories.find((c) => c.id === id)?.name;

  const confirmDelete = async () => {
    if (!deleting) return;
    try {
      const r = await adminApi.DELETE("/api/v1/admin/profiles/{profile_id}", { params: { path: { profile_id: deleting.id } } });
      if (!r.response.ok) unwrap(r);
      setProfiles((l) => l.filter((p) => p.id !== deleting.id));
      toast(t("prof.deleted"));
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setDeleting(null);
    }
  };

  return (
    <>
      <PageTitle title={t("prof.title")} action={<Button variant="primary" onClick={() => setEditing("new")}>{t("prof.add")}</Button>} />
      <p className="mb-4 text-sm text-muted">
        {t("prof.intro")}
      </p>
      {data.loading && !data.data ? (
        <Spinner />
      ) : profiles.length === 0 ? (
        <Card className="text-center text-sm text-muted">{t("prof.empty")}</Card>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {profiles.map((p) => (
            <li key={p.id}>
              <Card className="flex h-full flex-col">
                <div className="flex items-center gap-3">
                  <Avatar id={p.id} name={p.name} avatar={p.avatar} size={48} />
                  <div className="min-w-0">
                    <p className="truncate text-lg font-semibold">{p.name}</p>
                    <div className="mt-1 flex flex-wrap gap-1">
                      {p.has_pin && <Badge>{t("prof.hasPin")}</Badge>}
                      {p.autoplay_next && <Badge tone="blue">{t("prof.autoplay")}</Badge>}
                    </div>
                  </div>
                </div>
                <div className="mt-3 flex-1 text-sm">
                  {p.all_categories ? (
                    <Badge tone="green">{t("prof.allCategories")}</Badge>
                  ) : p.category_ids.length === 0 ? (
                    <Badge tone="yellow">{t("prof.noCategories")}</Badge>
                  ) : (
                    <div className="flex flex-wrap gap-1">
                      {p.category_ids.map((id) => (
                        <Badge key={id}>{catName(id) ?? id}</Badge>
                      ))}
                    </div>
                  )}
                </div>
                <div className="mt-4 flex gap-2">
                  <Button className="flex-1 !py-2" onClick={() => setEditing(p)}>
                    {t("common.edit")}
                  </Button>
                  <Button className="!py-2" variant="ghost" onClick={() => setDeleting(p)}>
                    {t("common.delete")}
                  </Button>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}

      <ProfileForm
        target={editing}
        categories={categories}
        onClose={() => setEditing(null)}
        onSaved={(p, isNew) => {
          setProfiles((l) => (isNew ? [...l, p] : l.map((x) => (x.id === p.id ? p : x))));
          setEditing(null);
          toast(isNew ? t("prof.created") : t("common.saved"));
        }}
      />
      <ConfirmDialog
        open={!!deleting}
        title={t("prof.deleteTitle")}
        message={t("prof.deleteMessage", { name: deleting?.name ?? "" })}
        confirmLabel={t("common.delete")}
        onConfirm={confirmDelete}
        onClose={() => setDeleting(null)}
      />
    </>
  );
}

function ProfileForm({
  target,
  categories,
  onClose,
  onSaved,
}: {
  target: AdminProfile | "new" | null;
  categories: Category[];
  onClose: () => void;
  onSaved: (p: AdminProfile, isNew: boolean) => void;
}) {
  const { t } = useI18n();
  const isNew = target === "new";
  const [name, setName] = useState("");
  const [avatar, setAvatar] = useState<string | null>(null);
  const [allCategories, setAllCategories] = useState(false);
  const [categoryIds, setCategoryIds] = useState<number[]>([]);
  const [autoplay, setAutoplay] = useState(false);
  const [pinMode, setPinMode] = useState<"keep" | "set" | "clear">("keep");
  const [pin, setPin] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    if (!target) return;
    const p = target === "new" ? null : target;
    setName(p?.name ?? "");
    setAvatar(p?.avatar ?? AVATAR_EMOJIS[7]);
    setAllCategories(p?.all_categories ?? false);
    setCategoryIds(p?.category_ids ?? []);
    setAutoplay(p?.autoplay_next ?? false);
    setPinMode(p ? "keep" : "clear");
    setPin("");
    setError(undefined);
  }, [target]);

  const hadPin = target !== "new" && !!target?.has_pin;
  const pinValid = /^\d{4,6}$/.test(pin);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    if (pinMode === "set" && !pinValid) {
      setError(t("prof.pinInvalid"));
      return;
    }
    setBusy(true);
    setError(undefined);
    try {
      let saved: AdminProfile;
      if (target === "new") {
        saved = unwrap(
          await adminApi.POST("/api/v1/admin/profiles", {
            body: {
              name: name.trim(),
              avatar,
              all_categories: allCategories,
              category_ids: categoryIds,
              autoplay_next: autoplay,
              pin: pinMode === "set" ? pin : null,
            },
          }),
        );
      } else {
        saved = unwrap(
          await adminApi.PATCH("/api/v1/admin/profiles/{profile_id}", {
            params: { path: { profile_id: (target as AdminProfile).id } },
            body: {
              name: name.trim(),
              avatar,
              all_categories: allCategories,
              category_ids: categoryIds,
              autoplay_next: autoplay,
              pin: pinMode === "set" ? pin : null,
              clear_pin: pinMode === "clear" && hadPin,
            },
          }),
        );
      }
      onSaved(saved, isNew);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const pinChoice = (mode: "keep" | "set" | "clear", label: string) => (
    <button
      type="button"
      onClick={() => setPinMode(mode)}
      className={`rounded-lg px-3 py-1.5 text-sm font-medium ${pinMode === mode ? "bg-fg text-bg" : "bg-surface-2 hover:bg-line"}`}
    >
      {label}
    </button>
  );

  return (
    <Modal open={!!target} onClose={onClose} title={isNew ? t("prof.new") : t("prof.edit")}>
      <form onSubmit={save} className="-mx-1 max-h-[72vh] overflow-y-auto px-1">
        <Field label={t("common.name")}>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder={t("prof.namePlaceholder")} className={inputClass} required />
        </Field>
        <Field label={t("prof.avatar")} group>
          <div className="grid grid-cols-10 gap-1">
            {AVATAR_EMOJIS.map((e) => (
              <button
                key={e}
                type="button"
                onClick={() => setAvatar(e)}
                aria-pressed={avatar === e}
                aria-label={t("prof.chooseAvatar", { e })}
                className={`flex aspect-square items-center justify-center rounded-lg text-xl ${avatar === e ? "bg-fg/90" : "hover:bg-surface-2"}`}
              >
                {e}
              </button>
            ))}
          </div>
        </Field>
        <div className="mb-4">
          <Toggle label={t("prof.allCategories")} checked={allCategories} onChange={setAllCategories} />
          <p className="mt-1.5 text-xs text-muted">{t("prof.allCategoriesHint")}</p>
        </div>
        {!allCategories && (
          <Field label={t("prof.categories")} group>
            <CategoryPicker categories={categories} value={categoryIds} onChange={setCategoryIds} />
          </Field>
        )}
        <div className="mb-4">
          <Toggle label={t("prof.autoplayLong")} checked={autoplay} onChange={setAutoplay} />
          <p className="mt-1.5 text-xs text-muted">{t("prof.autoplayHint")}</p>
        </div>
        <Field label={t("prof.pin")} group>
          <div className="flex flex-wrap gap-2">
            {hadPin && pinChoice("keep", t("prof.keepPin"))}
            {pinChoice("set", hadPin ? t("prof.changePin") : t("prof.setPin"))}
            {pinChoice("clear", hadPin ? t("prof.removePin") : t("prof.noPin"))}
          </div>
          {pinMode === "set" && (
            <input
              value={pin}
              onChange={(e) => setPin(e.target.value.replace(/\D/g, "").slice(0, 6))}
              inputMode="numeric"
              aria-label={t("prof.newPin")}
              placeholder={t("prof.pinPlaceholder")}
              className={`${inputClass} mt-2 tracking-[0.4em]`}
            />
          )}
        </Field>
        {error && <p className="mb-3 text-sm text-[#ff8589]">{error}</p>}
        <Button type="submit" variant="primary" className="w-full" disabled={busy || !name.trim() || (pinMode === "set" && !pinValid)}>
          {isNew ? t("prof.create") : t("common.save")}
        </Button>
      </form>
    </Modal>
  );
}
