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

  const addBonus = async (p: AdminProfile, minutes: number) => {
    try {
      const updated = unwrap(
        await adminApi.POST("/api/v1/admin/profiles/{profile_id}/bonus", {
          params: { path: { profile_id: p.id } },
          body: { minutes },
        }),
      );
      setProfiles((l) => l.map((x) => (x.id === p.id ? updated : x)));
      toast(t("prof.bonusAdded", { n: minutes }));
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  };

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
                      {p.allow_offline && <Badge tone="blue">{t("prof.offlineBadge")}</Badge>}
                      {p.allowed_start && p.allowed_end && (
                        <Badge>
                          {p.allowed_start}–{p.allowed_end}
                        </Badge>
                      )}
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
                <TodayUsage profile={p} onBonus={(m) => addBonus(p, m)} />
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

function TodayUsage({ profile, onBonus }: { profile: AdminProfile; onBonus: (minutes: number) => void }) {
  const { t } = useI18n();
  const used = Math.floor((profile.today_used_sec ?? 0) / 60);
  const limit = profile.today_limit_sec != null ? Math.floor(profile.today_limit_sec / 60) : null;
  const hasLimit = profile.limit_weekday_min != null || profile.limit_weekend_min != null;
  const pct = limit ? Math.min(100, (used / Math.max(limit, 1)) * 100) : 0;
  return (
    <div className="mt-3 rounded-lg bg-surface-2 p-3 text-sm">
      <div className="flex items-center justify-between gap-2">
        <span className={limit != null && used >= limit ? "font-semibold text-[#ff8589]" : ""}>
          {limit != null ? t("prof.today", { used, limit }) : t("prof.todayNoLimit", { used })}
        </span>
        {hasLimit && (
          <span className="flex gap-1">
            {[15, 30].map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => onBonus(m)}
                className="rounded-md bg-bg px-2 py-1 text-xs font-semibold hover:bg-line"
              >
                {t("prof.addMinutes", { n: m })}
              </button>
            ))}
          </span>
        )}
      </div>
      {limit != null && (
        <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-bg">
          <div className={`h-full ${pct >= 100 ? "bg-accent" : "bg-[#30a46c]"}`} style={{ width: `${pct}%` }} />
        </div>
      )}
    </div>
  );
}

const isTime = (v: string) => /^([01]\d|2[0-3]):[0-5]\d$/.test(v);

/** Typing "730" gives "07:30", "19" gives "19:00", "1930" gives "19:30". Anything else is left for the check on save. */
function normalizeTime(raw: string): string {
  const v = raw.trim();
  if (v === "") return "";
  const m = v.match(/^(\d{1,2})(?::(\d{1,2}))?$/) ?? v.match(/^(\d{1,2})(\d{2})$/);
  if (!m) return v;
  const h = Number(m[1]);
  const min = m[2] != null ? Number(m[2]) : 0;
  if (h > 23 || min > 59) return v;
  return `${String(h).padStart(2, "0")}:${String(min).padStart(2, "0")}`;
}

/** Typed hh:mm with a clear button. iOS's native time picker can't be emptied once set
 * (its "Reset" only goes back to the starting value), so this is a plain text field. */
function TimeField({ value, onChange, label }: { value: string; onChange: (v: string) => void; label: string }) {
  const { t } = useI18n();
  const onType = (raw: string) => {
    let v = raw.replace(/[^\d:]/g, "");
    if (!v.includes(":") && v.length > 2 && v.length <= 4 && !(v.length === 3 && Number(v.slice(0, 2)) > 23)) {
      v = `${v.slice(0, 2)}:${v.slice(2)}`;
    }
    onChange(v.slice(0, 5));
  };
  const bad = value !== "" && !isTime(value);
  return (
    <span className="relative inline-flex">
      <input
        type="text"
        inputMode="numeric"
        autoComplete="off"
        value={value}
        onChange={(e) => onType(e.target.value)}
        onBlur={() => onChange(normalizeTime(value))}
        placeholder={t("prof.timePlaceholder")}
        aria-label={label}
        aria-invalid={bad || undefined}
        className={`${inputClass} !w-[6.5rem] pr-8 tabular-nums ${bad ? "!border-[#ff8589]" : ""}`}
      />
      {value !== "" && (
        <button
          type="button"
          onClick={() => onChange("")}
          aria-label={`${t("prof.timeClear")}: ${label}`}
          className="absolute right-1 top-1/2 flex h-6 w-6 -translate-y-1/2 items-center justify-center rounded-full text-muted hover:bg-line hover:text-fg"
        >
          ×
        </button>
      )}
    </span>
  );
}

const minutesOrNull = (v: string): number | null => (v.trim() === "" ? null : Math.max(0, Math.min(1440, Number(v) || 0)));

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
  const [weekday, setWeekday] = useState("");
  const [weekend, setWeekend] = useState("");
  const [windowStart, setWindowStart] = useState("");
  const [windowEnd, setWindowEnd] = useState("");
  const [allowOffline, setAllowOffline] = useState(false);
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
    setWeekday(p?.limit_weekday_min != null ? String(p.limit_weekday_min) : "");
    setWeekend(p?.limit_weekend_min != null ? String(p.limit_weekend_min) : "");
    setWindowStart(p?.allowed_start ?? "");
    setWindowEnd(p?.allowed_end ?? "");
    setAllowOffline(p?.allow_offline ?? false);
    setError(undefined);
  }, [target]);

  const hadPin = target !== "new" && !!target?.has_pin;
  const pinValid = /^(\d{4}|\d{6})$/.test(pin);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    if (pinMode === "set" && !pinValid) {
      setError(t("prof.pinInvalid"));
      return;
    }
    if ((windowStart && !isTime(windowStart)) || (windowEnd && !isTime(windowEnd))) {
      setError(t("prof.timeInvalid"));
      return;
    }
    if (!!windowStart !== !!windowEnd) {
      setError(t("err.window_needs_start_and_end"));
      return;
    }
    const limits = {
      limit_weekday_min: minutesOrNull(weekday),
      limit_weekend_min: minutesOrNull(weekend),
      allowed_start: windowStart || null,
      allowed_end: windowEnd || null,
      allow_offline: allowOffline,
    };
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
              ...limits,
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
              ...limits,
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
        <fieldset className="mb-4 rounded-xl border border-line p-3">
          <legend className="px-1 text-sm font-semibold">{t("prof.screenTime")}</legend>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-sm">
              <span className="mb-1 block text-muted">{t("prof.weekday")}</span>
              <input
                value={weekday}
                onChange={(e) => setWeekday(e.target.value.replace(/\D/g, "").slice(0, 4))}
                inputMode="numeric"
                placeholder={t("prof.noLimit")}
                className={inputClass}
              />
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-muted">{t("prof.weekend")}</span>
              <input
                value={weekend}
                onChange={(e) => setWeekend(e.target.value.replace(/\D/g, "").slice(0, 4))}
                inputMode="numeric"
                placeholder={t("prof.noLimit")}
                className={inputClass}
              />
            </label>
          </div>
          <p className="mt-1.5 text-xs text-muted">{t("prof.limitHint")}</p>
          <p className="mb-1 mt-3 text-sm text-muted">{t("prof.window")}</p>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span>{t("prof.windowFrom")}</span>
            <TimeField value={windowStart} onChange={setWindowStart} label={`${t("prof.window")} ${t("prof.windowFrom")}`} />
            <span>{t("prof.windowTo")}</span>
            <TimeField value={windowEnd} onChange={setWindowEnd} label={`${t("prof.window")} ${t("prof.windowTo")}`} />
            {(windowStart || windowEnd) && (
              <button
                type="button"
                onClick={() => {
                  setWindowStart("");
                  setWindowEnd("");
                }}
                className="rounded-lg bg-surface-2 px-3 py-2 text-sm font-medium hover:bg-line"
              >
                {t("prof.windowClear")}
              </button>
            )}
          </div>
          <p className="mt-1.5 text-xs text-muted">{t("prof.windowHint")}</p>
        </fieldset>
        <div className="mb-4">
          <Toggle label={t("prof.offline")} checked={allowOffline} onChange={setAllowOffline} />
          <p className="mt-1.5 text-xs text-muted">{t("prof.offlineHint")}</p>
        </div>
        {error && <p className="mb-3 text-sm text-[#ff8589]">{error}</p>}
        <Button type="submit" variant="primary" className="w-full" disabled={busy || !name.trim() || (pinMode === "set" && !pinValid)}>
          {isNew ? t("prof.create") : t("common.save")}
        </Button>
      </form>
    </Modal>
  );
}
