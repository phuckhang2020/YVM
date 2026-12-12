import { useEffect, useState, type FormEvent } from "react";
import { adminApi, errorMessage, unwrap, type Category, type Channel, type ChannelItem } from "../../api/client";
import { Spinner } from "../../components/ui";
import { formatDuration, timeAgo } from "../../lib/format";
import { useAsync } from "../../lib/useAsync";
import { Badge, Button, Card, CategoryPicker, ConfirmDialog, Field, PageTitle, inputClass, qualityLabel, useToast } from "./kit";
import { useI18n } from "../../i18n";

const INTERVALS = [3, 6, 12, 24];

export default function Channels() {
  const { t } = useI18n();
  const toast = useToast();
  const data = useAsync(async () => {
    const [channels, items, categories, settings] = await Promise.all([
      adminApi.GET("/api/v1/admin/channels").then(unwrap),
      adminApi.GET("/api/v1/admin/channel-items").then(unwrap),
      adminApi.GET("/api/v1/admin/categories").then(unwrap),
      adminApi.GET("/api/v1/admin/settings").then(unwrap),
    ]);
    return { channels, items, categories, settings };
  }, []);
  const [channels, setChannels] = useState<Channel[]>([]);
  const [items, setItems] = useState<ChannelItem[]>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [unfollowing, setUnfollowing] = useState<Channel | null>(null);

  useEffect(() => {
    if (!data.data) return;
    setChannels(data.data.channels);
    setItems(data.data.items);
    setSelected([]);
  }, [data.data]);
  const categories = data.data?.categories ?? [];
  const qualities = data.data?.settings.allowed_qualities ?? [360, 480, 720, 1080];

  const refreshInbox = async () => {
    const [list, inbox] = await Promise.all([
      adminApi.GET("/api/v1/admin/channels").then(unwrap),
      adminApi.GET("/api/v1/admin/channel-items").then(unwrap),
    ]);
    setChannels(list);
    setItems(inbox);
    setSelected((s) => s.filter((id) => inbox.some((i) => i.id === id)));
  };

  const decide = async (ids: number[], approve: boolean) => {
    if (ids.length === 0) return;
    try {
      if (approve) {
        unwrap(await adminApi.POST("/api/v1/admin/channel-items/approve", { body: { ids } }));
        toast(t("ch.approved", { n: ids.length }));
      } else {
        const r = await adminApi.POST("/api/v1/admin/channel-items/reject", { body: { ids } });
        if (!r.response.ok) unwrap(r);
        toast(t("ch.rejected", { n: ids.length }));
      }
      await refreshInbox();
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  };

  const checkNow = async (ch: Channel) => {
    setBusyId(ch.id);
    try {
      unwrap(await adminApi.POST("/api/v1/admin/channels/{channel_id}/check", { params: { path: { channel_id: ch.id } } }));
      await refreshInbox();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusyId(null);
    }
  };

  const setEnabled = async (ch: Channel, enabled: boolean) => {
    try {
      const updated = unwrap(
        await adminApi.PATCH("/api/v1/admin/channels/{channel_id}", {
          params: { path: { channel_id: ch.id } },
          body: { enabled },
        }),
      );
      setChannels((l) => l.map((x) => (x.id === ch.id ? updated : x)));
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  };

  const confirmUnfollow = async () => {
    if (!unfollowing) return;
    try {
      const r = await adminApi.DELETE("/api/v1/admin/channels/{channel_id}", {
        params: { path: { channel_id: unfollowing.id } },
      });
      if (!r.response.ok) unwrap(r);
      await refreshInbox();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setUnfollowing(null);
    }
  };

  const allSelected = items.length > 0 && selected.length === items.length;

  return (
    <>
      <PageTitle title={t("admin.channels")} />
      <p className="mb-4 text-sm text-muted">{t("ch.intro")}</p>
      {data.loading && !data.data ? (
        <Spinner />
      ) : (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
          <Card>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-semibold">
                {t("ch.inbox")} {items.length > 0 && <Badge tone="yellow">{items.length}</Badge>}
              </h2>
              {items.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  <Button className="!py-1.5" onClick={() => setSelected(allSelected ? [] : items.map((i) => i.id))}>
                    {allSelected ? t("add.selectNone") : t("ch.selectAll")}
                  </Button>
                  <Button className="!py-1.5" variant="ghost" disabled={!selected.length} onClick={() => decide(selected, false)}>
                    {t("ch.rejectSelected", { n: selected.length })}
                  </Button>
                  <Button className="!py-1.5" variant="primary" disabled={!selected.length} onClick={() => decide(selected, true)}>
                    {t("ch.approveSelected", { n: selected.length })}
                  </Button>
                </div>
              )}
            </div>
            {items.length === 0 ? (
              <p className="py-6 text-center text-sm text-muted">{t("ch.inboxEmpty")}</p>
            ) : (
              <ul className="flex flex-col gap-2">
                {items.map((item) => (
                  <li key={item.id} className="flex items-center gap-3 rounded-lg p-1.5 hover:bg-surface-2">
                    <input
                      type="checkbox"
                      checked={selected.includes(item.id)}
                      onChange={(e) =>
                        setSelected((s) => (e.target.checked ? [...s, item.id] : s.filter((x) => x !== item.id)))
                      }
                      aria-label={item.title}
                      className="h-4 w-4 shrink-0 accent-[var(--color-accent)]"
                    />
                    <a
                      href={`https://www.youtube.com/watch?v=${item.youtube_id}`}
                      target="_blank"
                      rel="noreferrer"
                      className="relative aspect-video w-28 shrink-0 overflow-hidden rounded bg-surface-2"
                    >
                      {item.thumbnail_url && <img src={item.thumbnail_url} alt="" loading="lazy" className="h-full w-full object-cover" />}
                      {item.duration_sec ? (
                        <span className="absolute bottom-1 right-1 rounded bg-black/80 px-1 text-[10px]">
                          {formatDuration(item.duration_sec)}
                        </span>
                      ) : null}
                    </a>
                    <div className="min-w-0 flex-1">
                      <p className="line-clamp-2 text-sm font-medium">{item.title}</p>
                      <p className="truncate text-xs text-muted">
                        {item.channel_name} · {t("ch.found", { ago: timeAgo(item.found_at) })}
                      </p>
                    </div>
                    <div className="flex shrink-0 flex-col gap-1 sm:flex-row">
                      <Button className="!px-3 !py-1" variant="primary" onClick={() => decide([item.id], true)}>
                        {t("ch.approve")}
                      </Button>
                      <Button className="!px-3 !py-1" variant="ghost" onClick={() => decide([item.id], false)}>
                        {t("ch.reject")}
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <div className="flex flex-col gap-4">
            <FollowForm
              categories={categories}
              qualities={qualities}
              onFollowed={async (ch) => {
                toast(t("ch.followed", { name: ch.name, n: ch.pending_count }));
                await refreshInbox();
              }}
            />
            <Card>
              <h2 className="mb-3 font-semibold">{t("ch.list")}</h2>
              {channels.length === 0 ? (
                <p className="text-sm text-muted">{t("ch.none")}</p>
              ) : (
                <ul className="flex flex-col gap-3">
                  {channels.map((ch) => (
                    <li key={ch.id} className="rounded-lg bg-surface-2 p-3">
                      <div className="flex items-start justify-between gap-2">
                        <a href={ch.url} target="_blank" rel="noreferrer" className="min-w-0 truncate font-medium hover:underline">
                          {ch.name}
                        </a>
                        {!ch.enabled ? (
                          <Badge>{t("ch.paused")}</Badge>
                        ) : ch.pending_count > 0 ? (
                          <Badge tone="yellow">{t("ch.pending", { n: ch.pending_count })}</Badge>
                        ) : null}
                      </div>
                      <p className="mt-1 text-xs text-muted">
                        {ch.last_checked_at ? t("ch.lastChecked", { ago: timeAgo(ch.last_checked_at) }) : t("ch.neverChecked")}
                        {" · "}
                        {t("ch.every")} {t("ch.everyHours", { n: ch.check_every_hours })}
                      </p>
                      {ch.last_error && <p className="mt-1 line-clamp-2 text-xs text-[#ff8589]">{ch.last_error}</p>}
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        <Button className="!px-2.5 !py-1 text-xs" disabled={busyId === ch.id} onClick={() => checkNow(ch)}>
                          {busyId === ch.id ? t("ch.following") : t("ch.checkNow")}
                        </Button>
                        <Button className="!px-2.5 !py-1 text-xs" onClick={() => setEnabled(ch, !ch.enabled)}>
                          {ch.enabled ? t("ch.pause") : t("ch.resume")}
                        </Button>
                        <Button className="!px-2.5 !py-1 text-xs" variant="ghost" onClick={() => setUnfollowing(ch)}>
                          {t("ch.unfollow")}
                        </Button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      )}
      <ConfirmDialog
        open={!!unfollowing}
        title={t("ch.unfollowTitle")}
        message={t("ch.unfollowMessage", { name: unfollowing?.name ?? "" })}
        confirmLabel={t("ch.unfollow")}
        onConfirm={confirmUnfollow}
        onClose={() => setUnfollowing(null)}
      />
    </>
  );
}

function FollowForm({
  categories,
  qualities,
  onFollowed,
}: {
  categories: Category[];
  qualities: number[];
  onFollowed: (ch: Channel) => void | Promise<void>;
}) {
  const { t } = useI18n();
  const [url, setUrl] = useState("");
  const [categoryIds, setCategoryIds] = useState<number[]>([]);
  const [quality, setQuality] = useState<string>("");
  const [every, setEvery] = useState(6);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(undefined);
    try {
      const ch = unwrap(
        await adminApi.POST("/api/v1/admin/channels", {
          body: {
            url: url.trim(),
            category_ids: categoryIds,
            quality: quality ? Number(quality) : null,
            check_every_hours: every,
          },
        }),
      );
      setUrl("");
      await onFollowed(ch);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <h2 className="mb-3 font-semibold">{t("ch.follow")}</h2>
      <form onSubmit={submit}>
        <Field label={t("ch.url")} hint={t("ch.urlHint")}>
          <input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://www.youtube.com/@..." className={inputClass} required />
        </Field>
        <Field label={t("ch.categories")} group>
          <CategoryPicker categories={categories} value={categoryIds} onChange={setCategoryIds} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label={t("ch.quality")}>
            <select value={quality} onChange={(e) => setQuality(e.target.value)} className={inputClass}>
              <option value="">{t("ch.qualityDefault")}</option>
              {qualities.map((q) => (
                <option key={q} value={q}>
                  {qualityLabel(q)}
                </option>
              ))}
            </select>
          </Field>
          <Field label={t("ch.every")}>
            <select value={every} onChange={(e) => setEvery(Number(e.target.value))} className={inputClass}>
              {INTERVALS.map((h) => (
                <option key={h} value={h}>
                  {t("ch.everyHours", { n: h })}
                </option>
              ))}
            </select>
          </Field>
        </div>
        {error && <p className="mb-3 text-sm text-[#ff8589]">{error}</p>}
        <Button type="submit" variant="primary" className="w-full" disabled={busy || !url.trim()}>
          {busy ? t("ch.following") : t("ch.follow")}
        </Button>
      </form>
    </Card>
  );
}
